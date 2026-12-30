# Aetos Tally adapter

A small Python program for the Windows machine that runs TallyPrime. It connects to the
Aetos server (its public URL), picks up commands, forwards their XML to TallyPrime at
`http://127.0.0.1:9000` and returns Tally's raw reply.

It holds no AI, Tally business logic or XML templates, runs no shell commands, and the
Tally address is fixed in code. Before forwarding, it checks the client ID, the action
name (`get_company`, `get_ledgers`, `get_inventory`, `create_sales_order`, `verify_sales_order`) and a signature made
with the demo token. It never retries a write.

## Requirements

- Windows with Python 3.8+ (with pip)
- TallyPrime running, the test company loaded, and the HTTP server enabled on port 9000
  (F1 Help → Settings → Connectivity → Client/Server configuration: *TallyPrime acts as*
  **Both** or **Server**, port **9000**)
- The Aetos server URL (its tunnel), reachable from this machine

## Install and start (PowerShell)

```powershell
python -m pip install aetos-tally-adapter
python -m aetos_adapter --server https://<SERVER_URL> --client-id client_001
```

The adapter asks for the demo token (input is hidden). It remembers the server URL and
client ID in `%APPDATA%\aetos-adapter\config.json` (never the token), so next time this is enough:

```powershell
python -m aetos_adapter
```

Keep the window open during the demo. Press Ctrl+C to stop.

One line (Windows PowerShell 5.1):

```powershell
python -m pip install aetos-tally-adapter; if ($LASTEXITCODE -eq 0) { python -m aetos_adapter --server https://<SERVER_URL> --client-id client_001 }
```

## Update

```powershell
python -m pip install --upgrade aetos-tally-adapter
python -m aetos_adapter --version
```

To install one exact version: `python -m pip install aetos-tally-adapter==0.3.1`.

## Options

```text
--server URL      Aetos server URL, e.g. https://your-tunnel.example.com
--client-id ID    Client ID configured on the server
--interval SECS   Poll interval, 3–5 seconds (default 4)
--no-save         Don't remember the server URL and client ID
--forget          Delete saved settings and exit
--version         Show the version
```

`aetos-adapter` works the same way if Python's Scripts folder is on PATH.

## Releasing a new version

1. Change `__version__` in `aetos_adapter/__init__.py` (the only place the version lives).
2. Commit and push to `main`.
3. Tag and push the tag:

   ```bash
   git tag v0.3.2
   git push origin v0.3.2
   ```

GitHub Actions (`.github/workflows/publish.yml`) builds the package and publishes it to PyPI.
The tag must match `__version__`, or the run stops. A version number can be published only once.

## Troubleshooting

| Message | Fix |
|---|---|
| Cannot reach the Aetos server | Check the server URL (open `<SERVER_URL>/status` in a browser) and that the server and its tunnel are running. |
| Server rejected that token or client ID | Use the `DEMO_TOKEN` and `CLIENT_ID` from the server's `.env`. |
| TallyPrime NOT reachable on port 9000 | Open TallyPrime, load the company, enable the HTTP server on port 9000. <http://127.0.0.1:9000> in a browser should answer. |
