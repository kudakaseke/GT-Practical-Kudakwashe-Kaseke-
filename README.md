# Wiremit Transfers

A local web application for creating, viewing, and cancelling demo USD transfers. It uses Python, SQLite, and plain HTML, CSS, and JavaScript. The backend enforces the transfer rules and serves the web page at the same address as the API.

## Start on Windows

Open PowerShell in the repository root, the folder containing `app.py`. With Python 3.13 or newer installed, run the following commands. The project uses Python's standard library, so there are no packages to install.

```powershell
python -m database.setup
python app.py
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) and sign in with a demo customer name such as **Kudakwashe Kaseke**. The Home page links to **Send Money** and **Transaction History**. Use **Ctrl+C** in PowerShell to stop the server.

The setup command creates `database/wiremit.sqlite3` from the schema and sample SQL when the file is missing. Running setup again preserves existing records. The SQLite file is generated locally.

## Where to look

| Location | What goes there |
| --- | --- |
| [`app.py`](app.py) | Fee calculation, input validation, API routes, and the local web server |
| [`database/`](database/) | `schema.sql`, `seed.sql`, `queries.sql`, and `setup.py` for creating and querying the SQLite database |
| [`Web/`](Web/) | [`signin.html`](Web/signin.html), [`home.html`](Web/home.html), [`sendmoney.html`](Web/sendmoney.html), and [`transactionhistory.html`](Web/transactionhistory.html), with shared [`#style.css`](Web/%23style.css) and [`app.js`](Web/app.js) |
| [`tests/test_transfers.py`](tests/test_transfers.py) | Automated fee and API tests |
| [`Dockerfile`](Dockerfile) and [`docker-compose.yml`](docker-compose.yml) | The app image and the database setup and API services |
| [`.github/workflows/tests.yml`](.github/workflows/tests.yml) | The GitHub Actions workflow that checks Python and Docker Compose |

## How the five tasks are handled

1. **Database.** `database/schema.sql` defines customers, recipients, and transfers. Foreign keys enforce that the selected recipient belongs to the transfer's customer. Constraints enforce the amount limits, fee minimum, total, and allowed statuses. `database/seed.sql` adds three customers, four recipients, and ten transfers to a fresh database. `database/queries.sql` contains the three reports.
2. **Fee.** `calculate_fee` in `app.py` applies 3%, enforces a USD 2.00 minimum, and rounds half up to the nearest cent. The original `0.3` charged 30%, `==` compared without applying the minimum, and `round(fee)` rounded to whole dollars. The tests cover every example in the brief and an extra rounding case.
3. **API and web page.** The API validates input and saves new transfers as `PENDING`. A single conditional database update ensures only one request can cancel a pending transfer. The browser uses these same endpoints to create transfers, show history, filter by status, and cancel. It calls `/quote` for the live fee preview, so the preview and the saved transfer use the same calculation.
4. **Run it anywhere.** The `Dockerfile` packages the API and pages. Compose runs a short setup job that loads the schema and sample data into a shared volume before starting the API. `.env.example` documents the local and Compose settings. The GitHub Actions workflow verifies the tests and Docker Compose setup.
5. **Present.** Follow the walkthrough below to create a valid transfer, see an invalid request rejected, cancel a pending transfer, and show all three SQL reports.

## Run the tests and reports

```powershell
python -m unittest discover -s tests -v
python -m database.setup --reports
```

The tests create their own temporary databases. The reports use your active demo database and show pending transfers older than an hour, amounts and fees by customer for the current month, and customers without transfers.

## Run with Docker Compose

With Docker and Compose installed, run this from the project folder. The defaults match the local address above. To customize the defaults, run `Copy-Item .env.example .env` and edit `.env` first.

```powershell
docker compose up --build
```

Compose builds one image for both services. `db-init` prepares a SQLite database in the `sqlite-data` volume and exits with code `0`. A fresh volume starts with three customers, four recipients, and ten transfers. Once `api` starts, open [the app](http://127.0.0.1:8000/) or check [the health endpoint](http://127.0.0.1:8000/health) for `{"status": "ok"}`. Use your `WEB_PORT` value in the URL if you changed it.

To check the service status and show the SQL reports against the Docker database, use a second terminal in the repository root.

```powershell
docker compose ps -a
docker compose exec api python -m database.setup --reports
```

Run `docker compose down` to stop the services. Compose keeps the demo database in a named volume across restarts. If port 8000 is already in use, stop the Python server or set `WEB_PORT` in `.env` before starting Compose.

| Setting | Default | Used by |
| --- | --- | --- |
| `DB_PATH` | `database/wiremit.sqlite3` | Local Python and the database setup command |
| `APP_HOST` / `APP_PORT` | `127.0.0.1` / `8000` | Local server |
| `DB_FILENAME` | `wiremit.sqlite3` | Compose, inside the shared `/data` volume |
| `WEB_PORT` | `8000` | The host port exposed by Compose |

Set local environment variables in PowerShell before running setup and the server, for example `$env:DB_PATH = 'database/demo.sqlite3'`. SQLite uses a local file and has no database password.

## GitHub Actions

The **Transfer tests** workflow runs on pushes and pull requests. To run it manually, open **Actions → Transfer tests → Run workflow**. The workflow runs the Python tests, starts Docker Compose, checks all four pages and their assets, verifies the seed counts, and runs the SQL reports.

## API

| Method and path | Result |
| --- | --- |
| `GET /health` | `200` with `{"status": "ok"}`, or `503` if the database is unavailable |
| `POST /transfers` | Accepts `customerId`, `recipientId`, and USD `amount`. Returns `201` with the transfer or `400` with a validation error |
| `GET /transfers/{id}` | Returns the transfer, or `404` for a missing ID |
| `PATCH /transfers/{id}/cancel` | Returns the cancelled transfer, `409` for a transfer that is no longer pending, or `404` for a missing ID |
| `GET /customers/{id}/transfers` | Lists newest first. Supports an optional filter such as `?status=PENDING` |
| `GET /customers` | Lists demo customers for the name-only sign-in |
| `GET /customers/{id}/recipients` | Lists the customer's saved recipients |
| `GET /quote?amount=100.00` | Returns the USD amount, fee, and total |

## Walkthrough for the call

Start the rehearsal with a fresh database. Set `$env:DB_PATH = 'database/rehearsal.sqlite3'` in PowerShell before running setup and starting the app. If that file already exists, choose a new filename to get the original sample data. If port 8000 is already in use, set `$env:APP_PORT = '8001'` in that PowerShell window and open `http://127.0.0.1:8001` for the rehearsal.

1. Follow **Start on Windows** and sign in as **Kudakwashe Kaseke**. Open **Send Money** and choose a saved recipient. Enter `100.00`, point out the **$3.00** fee and **$103.00** total, then create the transfer.
2. Enter `9.99` and submit. Show the amount validation message. Open **Transaction History** and check that the valid transfer is the newest row and shows **Pending**.
3. Cancel the pending transfer you created. Select **Cancelled** in the history filter to find it again.
4. In a second PowerShell window in the repository root, set `$env:DB_PATH` to the same file you used for the rehearsal. Run `python -m database.setup --reports`. Show an older pending transfer, the monthly rollup, and **Nyasha Banda** as a customer with no transfers in the fresh sample data.
5. Explain why whole cents let the fee and SQL totals use exact arithmetic, then discuss the next improvement below.

## Choices and assumptions

- I focused on API validation and data integrity so fee calculation, recipient ownership, and transfer status rules apply consistently to every request. The browser pages make those rules easy to demonstrate.
- Name-only sign-in selects one of the seeded demo customers. The browser remembers that customer in the current tab until sign-out.
- SQLite is the brief's fallback and can run on this machine with Python alone. The data stores whole US cents and the API accepts amounts as JSON numbers or decimal strings with up to two decimal places. The minimum and maximum amounts are inclusive.
- Timestamps and monthly reports use UTC. The browser displays timestamps in the browser's local time zone. Monthly totals include transfers in all statuses and include zero totals for customers with no activity that month.
- A transfer starts as `PENDING` and can be cancelled. `PAID` and `FAILED` records in this practical come from the sample data.

## Next improvement

I would add server-side authentication and use the signed-in customer's identity to restrict access to their recipients, transfer history, and transfer actions.
