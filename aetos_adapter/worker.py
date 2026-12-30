"""Poll the server and forward commands to local Tally."""
import hashlib
import hmac
import platform
import socket
import time
from datetime import datetime

import requests

from . import __version__

TALLY_URL = "http://127.0.0.1:9000"
ALLOWED_ACTIONS = ("get_company", "get_ledgers", "get_inventory", "create_sales_order", "verify_sales_order")
TALLY_TIMEOUT = (5, 60)
SERVER_TIMEOUT = 15
PROBE_EVERY = 10
TALLY_CHECKS_TO_CHANGE = 2
SERVER_CHECKS_TO_CHANGE = 3


class AuthError(Exception):
    """Token or client ID rejected."""


class SteadyState:
    """A yes/no state that changes only after the same reading `needed` times in a row."""

    def __init__(self, needed):
        self.needed = needed
        self.value = None
        self.candidate = None
        self.count = 0

    def update(self, reading, force=False):
        """Feed a reading; True when the state changed."""
        if reading == self.value:
            self.candidate, self.count = None, 0
            return False
        if reading != self.candidate:
            self.candidate, self.count = reading, 0
        self.count += 1
        if force or self.value is None or self.count >= self.needed:
            self.value, self.candidate, self.count = reading, None, 0
            return True
        return False


def log(message):
    """Print a timestamped line."""
    print("[{:%H:%M:%S}] {}".format(datetime.now(), message), flush=True)


def decode_body(content):
    """Decode Tally's reply."""
    if content.startswith((b"\xff\xfe", b"\xfe\xff")):
        return content.decode("utf-16", errors="replace")
    if b"\x00" in content[:200]:
        return content.decode("utf-16-le", errors="replace")
    try:
        return content.decode("utf-8")
    except UnicodeDecodeError:
        return content.decode("latin-1")


def probe_tally():
    """Check if Tally is reachable."""
    try:
        response = requests.get(TALLY_URL, timeout=(2, 5))
        return True, decode_body(response.content).strip()[:80] or "HTTP {}".format(response.status_code)
    except requests.RequestException as exc:
        return False, type(exc).__name__


def forward_to_tally(xml):
    """POST XML to Tally once."""
    started = time.monotonic()
    try:
        response = requests.post(TALLY_URL, data=xml.encode("utf-8"),
                                 headers={"Content-Type": "text/xml; charset=utf-8"},
                                 timeout=TALLY_TIMEOUT)
    except requests.exceptions.ConnectTimeout:
        return {"ok": False, "delivered": False,
                "error": "Timed out connecting to TallyPrime on port 9000."}
    except requests.exceptions.ConnectionError as exc:
        refused = "NewConnectionError" in repr(exc) or "Failed to establish" in str(exc)
        if refused:
            return {"ok": False, "delivered": False,
                    "error": "TallyPrime is not listening on port 9000 (is it open with HTTP enabled?)."}
        return {"ok": False, "delivered": None, "error": "Connection to Tally dropped: {}".format(exc)}
    except requests.exceptions.Timeout:
        return {"ok": False, "delivered": None,
                "error": "TallyPrime did not answer within {} seconds.".format(TALLY_TIMEOUT[1])}
    except requests.RequestException as exc:
        return {"ok": False, "delivered": None, "error": "{}: {}".format(type(exc).__name__, exc)}

    return {
        "ok": True,
        "http_status": response.status_code,
        "raw_response": decode_body(response.content),
        "elapsed_ms": int((time.monotonic() - started) * 1000),
    }


class Worker:
    """Adapter worker."""

    def __init__(self, server, client_id, token, interval=4.0):
        self.client_id = client_id
        self.token = token.encode("utf-8")
        self.interval = interval
        self.session = requests.Session()
        self.session.headers.update({
            "X-Demo-Token": token,
            "X-Client-Id": client_id,
            "User-Agent": "aetos-tally-adapter/{}".format(__version__),
        })
        self.tally = SteadyState(TALLY_CHECKS_TO_CHANGE)
        self.tally_detail = ""
        self.last_probe = 0.0
        self.server = SteadyState(SERVER_CHECKS_TO_CHANGE)
        self.server_url = server.rstrip("/")
        self.unsent_result = None

    def _request(self, method, path, **kwargs):
        response = self.session.request(method, self.server_url + path, timeout=SERVER_TIMEOUT, **kwargs)
        if response.status_code == 401:
            raise AuthError(response.text)
        response.raise_for_status()
        return response.json()

    def heartbeat(self):
        """Send a heartbeat with Tally status."""
        if time.monotonic() - self.last_probe >= PROBE_EVERY:
            reachable, self.tally_detail = probe_tally()
            self._set_tally(reachable)
            self.last_probe = time.monotonic()
        self._request("POST", "/adapter/heartbeat", json={
            "client_id": self.client_id,
            "adapter_version": __version__,
            "hostname": socket.gethostname(),
            "platform": "{} {}".format(platform.system(), platform.release()),
            "tally_reachable": self.tally.value,
            "tally_detail": self.tally_detail,
        })

    def _set_tally(self, reachable, force=False):
        if self.tally.update(reachable, force):
            log("TallyPrime reachable on port 9000." if reachable
                else "TallyPrime NOT reachable on port 9000. Open Tally and enable the HTTP server.")

    def fetch_command(self):
        """Claim the next command."""
        return self._request("GET", "/adapter/commands").get("command")

    def send_result(self, result):
        self._request("POST", "/adapter/results", json=result)

    def check(self, command):
        """Return a refusal reason, or None."""
        if command.get("client_id") != self.client_id:
            return "client ID mismatch"
        if command.get("action") not in ALLOWED_ACTIONS:
            return "action '{}' is not allowed".format(command.get("action"))
        xml = command.get("xml")
        if not isinstance(xml, str) or not xml.strip():
            return "empty request"
        payload = "\n".join((str(command.get("id")), command["client_id"], command["action"], xml))
        expected = hmac.new(self.token, payload.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, str(command.get("signature") or "")):
            return "signature check failed"
        return None

    def execute(self, command):
        """Run one command."""
        short = str(command.get("id", "?"))[:8]
        reason = self.check(command)
        if reason:
            log("Refused command {}: {}".format(short, reason))
            return {"command_id": command.get("id"), "ok": False, "rejected": True,
                    "delivered": False, "error": reason}

        result = forward_to_tally(command["xml"])
        if result["ok"]:
            self.tally_detail = "answered"
            self._set_tally(True, force=True)
            self.last_probe = time.monotonic()
            log("{} ({}): Tally answered in {} ms.".format(command["action"], short, result["elapsed_ms"]))
        else:
            log("{} ({}) failed: {}".format(command["action"], short, result["error"]))
        return dict(result, command_id=command["id"])

    def _mark_server(self, up, detail=""):
        if self.server.update(up):
            log("Connected to {}".format(self.server_url) if up
                else "Cannot reach the Aetos server ({}). Retrying...".format(detail))

    def run(self):
        """Poll forever."""
        log("Adapter running for client {}. Keep this window open. Ctrl+C to stop.".format(self.client_id))
        while True:
            try:
                if self.unsent_result:
                    self.send_result(self.unsent_result)
                    self.unsent_result = None
                self.heartbeat()
                self._mark_server(True)
                command = self.fetch_command()
                if command:
                    self.unsent_result = self.execute(command)
                    self.send_result(self.unsent_result)
                    self.unsent_result = None
                    continue
            except AuthError:
                log("The server rejected the demo token or client ID. Stopping.")
                raise SystemExit(1)
            except (requests.RequestException, ValueError) as exc:
                self._mark_server(False, type(exc).__name__)
            time.sleep(self.interval)
