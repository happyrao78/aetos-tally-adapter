# Aetos Tally adapter

A small Python program for the Windows machine that runs TallyPrime. It connects to the
Aetos demo server over your LAN, picks up commands, forwards their XML to TallyPrime at
`http://127.0.0.1:9000` and returns Tally's raw reply.

It holds no AI, Tally business logic or XML templates, runs no shell commands, and the
Tally address is fixed in code. Before forwarding, it checks the client ID, the action
name (`get_company`, `get_ledgers`, `get_inventory`, `create_sales_order`, `verify_sales_order`) and a signature made
with the demo token. It never retries a write.

## Requirements

- Windows with Python 3.8+ (with pip) and Git
- TallyPrime running, the test company loaded, and the HTTP server enabled on port 9000
  (F1 Help → Settings → Connectivity → Client/Server configuration: *TallyPrime acts as*
  **Both** or **Server**, port **9000**)
- The Aetos server reachable from this machine on port 8000

## Install and start (PowerShell)

```powershell
python -m pip install "git+https://github.com/<ORG>/aetos-tally-adapter.git"
python -m aetos_adapter --server http://<MAC_LAN_IP>:8000 --client-id client_001
```

The adapter asks for the demo token (input is hidden). It remembers the server URL and
client ID in `%APPDATA%\aetos-adapter\config.json` (never the token), so next time this is enough:

```powershell
python -m aetos_adapter
```

Keep the window open during the demo. Press Ctrl+C to stop.

One line (Windows PowerShell 5.1):

```powershell
python -m pip install "git+https://github.com/<ORG>/aetos-tally-adapter.git"; if ($LASTEXITCODE -eq 0) { python -m aetos_adapter --server http://<MAC_LAN_IP>:8000 --client-id client_001 }
```

## Options

```text
--server URL      Aetos server URL, e.g. http://192.168.1.20:8000
--client-id ID    Client ID configured on the server
--interval SECS   Poll interval, 3–5 seconds (default 4)
--no-save         Don't remember the server URL and client ID
--forget          Delete saved settings and exit
--version         Show the version
```

`aetos-adapter` works the same way if Python's Scripts folder is on PATH.

## Troubleshooting

| Message | Fix |
|---|---|
| Cannot reach the Aetos server | Check the Mac's IP, that uvicorn runs with `--host 0.0.0.0`, and the Mac firewall. `Test-NetConnection <MAC_LAN_IP> -Port 8000` should succeed. |
| Server rejected that token or client ID | Use the `DEMO_TOKEN` and `CLIENT_ID` from the server's `.env`. |
| TallyPrime NOT reachable on port 9000 | Open TallyPrime, load the company, enable the HTTP server on port 9000. <http://127.0.0.1:9000> in a browser should answer. |
