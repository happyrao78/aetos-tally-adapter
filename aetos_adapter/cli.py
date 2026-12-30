"""Adapter command line."""
import argparse
import getpass
import json
import os
import sys
from pathlib import Path

import requests

from . import __version__
from .worker import AuthError, Worker, log


def config_path():
    """Path of the saved settings file."""
    base = os.environ.get("APPDATA") or str(Path.home() / ".config")
    return Path(base) / "aetos-adapter" / "config.json"


def load_saved():
    try:
        return json.loads(config_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_settings(server, client_id):
    path = config_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"server": server, "client_id": client_id}, indent=2), encoding="utf-8")
    except OSError as exc:
        log("Could not save settings ({}); continuing.".format(exc))


def parse_args(argv):
    parser = argparse.ArgumentParser(
        prog="aetos-adapter",
        description="Aetos ERP adapter: connects this machine's TallyPrime (http://127.0.0.1:9000) to your Aetos server.")
    parser.add_argument("--server", help="Aetos server URL, e.g. https://your-tunnel.example.com")
    parser.add_argument("--client-id", help="Client ID configured on the server, e.g. client_001")
    parser.add_argument("--interval", type=float, default=4.0, help="Poll interval in seconds, 3-5 (default 4)")
    parser.add_argument("--no-save", action="store_true", help="Do not remember the server URL and client ID")
    parser.add_argument("--forget", action="store_true", help="Delete saved settings and exit")
    parser.add_argument("--version", action="version", version="%(prog)s {}".format(__version__))
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)

    if args.forget:
        try:
            config_path().unlink()
            print("Saved settings deleted.")
        except OSError:
            print("No saved settings.")
        return 0

    saved = load_saved()
    server = (args.server or saved.get("server") or "").strip()
    client_id = (args.client_id or saved.get("client_id") or "").strip()
    if not server:
        server = input("Aetos server URL (e.g. https://your-tunnel.example.com): ").strip()
    if not client_id:
        client_id = input("Client ID (e.g. client_001): ").strip()
    server = server.rstrip("/")
    if not server.startswith(("http://", "https://")) or not client_id:
        print("A server URL starting with http:// and a client ID are required.")
        return 2

    interval = min(5.0, max(3.0, args.interval))
    print("Aetos Tally adapter {}".format(__version__))
    print("  Server : {}".format(server))
    print("  Client : {}".format(client_id))
    print("  Tally  : http://127.0.0.1:9000 (fixed)")

    worker = None
    for _ in range(3):
        token = getpass.getpass("Access token (input hidden): ").strip()
        if not token:
            continue
        candidate = Worker(server, client_id, token, interval)
        try:
            candidate.heartbeat()
        except AuthError:
            print("The server rejected that token or client ID. Try again.")
            continue
        except (requests.RequestException, ValueError) as exc:
            print("Cannot reach the Aetos server at {} ({}).".format(server, type(exc).__name__))
            print("Check the server URL and that the Aetos server is running.")
            return 2
        worker = candidate
        break
    if worker is None:
        print("No valid token after 3 attempts.")
        return 1

    if not args.no_save:
        save_settings(server, client_id)

    try:
        worker.run()
    except KeyboardInterrupt:
        print("\nAdapter stopped.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
