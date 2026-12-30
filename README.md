# Aetos ERP adapter

Connects an ERP running on a customer's own machine to the **Aetos** platform. The adapter
runs next to the ERP and keeps an outbound connection to the customer's Aetos server. It
carries out the ERP requests Aetos sends, such as reading stock or creating a sales order, and
returns the ERP's reply. Nothing is exposed to the internet.

| | |
|---|---|
| PyPI package | [`aetos-erp-adapter`](https://pypi.org/project/aetos-erp-adapter/) |
| Supported ERP | **TallyPrime** (Windows) |
| Planned | More ERPs will be added to the same adapter |
| Access | Licensed: works only with a server URL, client ID and access token issued by Aetos |

```text
Aetos server (issued URL) ◄── outbound HTTPS: heartbeat, fetch request, send reply ── adapter ──► ERP (same machine)
```

## Licensed access

The package is free to download, but **it does nothing on its own**. It works only with an
active Aetos license. With the license, Aetos gives each customer three things:

| What | Example | Where it is used |
|---|---|---|
| **Server URL** | `https://<your-aetos-server>` | `--server`, saved after the first start |
| **Client ID** | `client_001` | `--client-id`, saved after the first start |
| **Access token** | (secret) | Asked at every start, hidden while typing, never saved |

- The server accepts the adapter only when the client ID and the access token match. When they
  don't, the adapter stops with *The server rejected the access token or client ID*.
- Every request from the server is signed with the customer's access token. The adapter
  refuses any request whose signature, client ID or action name doesn't match.
- Keep the access token private. If it leaks, or a license ends, Aetos changes or revokes it.
  The adapter then stops working until a new token is entered.
- To get access, or to replace a lost token, contact Aetos. The adapter has no sign-up and
  no trial mode.

## Supported ERPs and tools

### TallyPrime

The adapter talks to TallyPrime's built-in XML server at `http://127.0.0.1:9000` on the same
machine. This address is fixed in the code, so the server cannot point the adapter anywhere else.

These are the only actions the adapter will run for TallyPrime:

| Tool | What it does | Kind |
|---|---|---|
| `get_company` | Reads the details of the companies open in Tally: name, address, GSTIN, PAN, state, financial year | read |
| `get_ledgers` | Reads ledgers: Sales Accounts and Sundry Debtors (customers) | read |
| `get_inventory` | Reads stock items: group, unit, closing quantity, rate and value | read |
| `create_sales_order` | Creates a Sales Order voucher: customer, item, quantity, rate, date, order number, due date | **write** |
| `verify_sales_order` | Finds a sales order by its order number, to confirm it was created | read |

Any other action is refused. The Aetos server builds each request, and the adapter only
delivers it to Tally. The server, not the adapter, decides when to send each request. For
example, it syncs the company, the ledgers and the stock when the adapter connects, and it
verifies every new sales order.

## How it works, and what it won't do

- It holds no business logic, no AI and no stored ERP data, and it runs no shell commands.
- It opens no port. It connects out to the Aetos server every few seconds (default 4).
- It never retries a write such as `create_sales_order`. If a reply cannot be sent back, it
  keeps the reply and sends it on the next loop.
- It prints a status line only when the state really changes: the ERP after 2 equal checks in
  a row, the server after 3. A brief network blip does not fill the terminal.

## Requirements

- Windows with Python 3.8 or newer, and pip
- An Aetos license: server URL, client ID and access token
- TallyPrime running, with the company loaded and the XML server on port 9000:
  **F1 Help → Settings → Connectivity → Client/Server configuration**. Set *TallyPrime acts
  as* to **Both** (or **Server**) and the port to **9000**. To check it, open
  <http://127.0.0.1:9000>: it should show *TallyPrime Server is Running*.
- Outbound internet access to the Aetos server URL. To check it, open `<SERVER_URL>/status`
  in a browser.

## Install and start (PowerShell)

```powershell
python -m pip install aetos-erp-adapter
python -m aetos_adapter --server https://<SERVER_URL> --client-id <CLIENT_ID>
```

Enter the access token when asked. The adapter saves the server URL and the client ID (never
the token) in `%APPDATA%\aetos-adapter\config.json`. From then on, this is enough:

```powershell
python -m aetos_adapter
```

Keep the window open while the adapter is in use. Press **Ctrl+C** to stop it.

### Switching from the old GitHub-zip install

Early test versions were installed from a GitHub zip under the name `aetos-tally-adapter`.
Remove that package first, because both packages contain the same `aetos_adapter` folder:

```powershell
python -m pip uninstall -y aetos-tally-adapter
python -m pip install aetos-erp-adapter
```

The saved settings stay.

## Update

```powershell
python -m pip install --upgrade aetos-erp-adapter
python -m aetos_adapter --version
```

To install one exact version, for example to roll back: `python -m pip install aetos-erp-adapter==0.3.1`.

## Options

```text
--server URL      Aetos server URL issued to you, e.g. https://your-aetos-server.example.com
--client-id ID    Client ID issued to you
--interval SECS   How often to contact the server, 3–5 seconds (default 4)
--no-save         Don't remember the server URL and client ID
--forget          Delete the saved server URL and client ID, then exit
--version         Show the version
```

If Python's Scripts folder is on PATH, the `aetos-adapter` command works the same way.

## Troubleshooting

| Message | Fix |
|---|---|
| Cannot reach the Aetos server | Check the server URL and the internet connection. `<SERVER_URL>/status` should open in a browser. If it doesn't, contact Aetos. |
| The server rejected the access token or client ID | Re-enter the token carefully, and check the client ID (`--forget`, then start again with the right values). If it still fails, the token may have been changed or the license may have ended: contact Aetos. |
| TallyPrime NOT reachable on port 9000 | Open TallyPrime, load the company, and enable the XML server on port 9000 (see Requirements). |
| `python -m aetos_adapter` runs an old version | Run `python -m pip uninstall -y aetos-tally-adapter`, then reinstall `aetos-erp-adapter`. |

---

## For Aetos maintainers

### Files

| File | Purpose |
|---|---|
| `aetos_adapter/__init__.py` | The version number. It is the only place the version is set. |
| `aetos_adapter/__main__.py` | Entry point for `python -m aetos_adapter` |
| `aetos_adapter/cli.py` | Reads the options, asks for the access token, saves and loads the settings, checks the ERP and the server, then starts the worker |
| `aetos_adapter/worker.py` | The loop: heartbeat, fetch a request, check it (client ID, allowed action, signature), forward it to the ERP, send back the reply |
| `pyproject.toml` | Package metadata: name `aetos-erp-adapter`, its one dependency (`requests`), and the `aetos-adapter` command |
| `.github/workflows/publish.yml` | Builds the package and publishes it to PyPI when a `v*` tag is pushed |

### Issuing access to a customer

On the customer's Aetos server, set `CLIENT_ID` and `DEMO_TOKEN` in its `.env`. `DEMO_TOKEN`
is the access token; use a long random value, for example from `openssl rand -hex 32`. Send the
customer the public server URL, the client ID and the token, and send the token over a
separate, private channel. To revoke access, change `DEMO_TOKEN` and restart the server. The
adapter sends the token in the `X-Demo-Token` header.

### Releasing a new version

1. Change `__version__` in `aetos_adapter/__init__.py`, e.g. to `0.3.3`.
2. Commit and push to `main`. A push to `main` alone publishes nothing.
3. Tag the commit and push the tag:

   ```bash
   git tag v0.3.3
   git push origin v0.3.3
   ```

GitHub Actions builds the package and publishes it to PyPI. Follow the run in the repository's
**Actions** tab. Once it succeeds, the new version and this README appear on PyPI.

Rules:

- The tag must match `__version__` (`v0.3.3` ↔ `0.3.3`), or the run stops before it publishes.
- A version number can be published only once. If a release is wrong, publish the next
  number. If a run failed before uploading, you can delete the tag and push it again.
- Use `0.x.Y` for fixes and `0.X.0` for new features, new ERPs or changes that need a matching
  server update.
- The PyPI page shows the README of the latest release. A README change appears there only
  with a new release.

### Adding another ERP

Add the ERP's fixed local address and its allowed actions in `worker.py`. Add it to *Supported
ERPs and tools* above, and release it as a new `0.X.0` version. The server must send the
matching requests.

### PyPI publishing setup (already done)

The workflow uses PyPI Trusted Publishing, so no PyPI token is stored in GitHub. PyPI project
`aetos-erp-adapter` has this trusted publisher: owner `happyrao78`, repository
`aetos-tally-adapter`, workflow `publish.yml`, environment `pypi`.

If you rename the GitHub repository or the workflow file, update the publisher on PyPI too:
**Your projects → aetos-erp-adapter → Publishing**. The package name in `pyproject.toml` must
stay `aetos-erp-adapter`. If it doesn't match, a release fails with *Non-user identities cannot
create new projects*.
