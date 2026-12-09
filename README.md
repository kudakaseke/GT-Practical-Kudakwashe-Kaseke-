# Wiremit Transfers

A Python and SQLite demo for creating, viewing, and cancelling USD transfers. I focused on API validation and data integrity so every request follows the same fee and transfer rules.

## Start the service

With Python 3.13 or newer, run these commands from the repository root.

```powershell
python -m database.setup
python app.py
```

Setup creates and seeds the database on first run. Open [127.0.0.1:8000](http://127.0.0.1:8000/) and sign in as **Kudakwashe Kaseke**. Press **Ctrl+C** to stop the server.

With Docker Compose available, `docker compose up --build` starts the app and sets up its database. Both startup methods use port `8000` by default.

## Run the tests and SQL reports

From the repository root, run these commands.

```powershell
python -m unittest discover -s tests -v
python -m database.setup --reports
```

[GitHub Actions](.github/workflows/tests.yml) also runs the tests and checks Docker startup and database seeding.

## Next improvements

- Add server-side authentication so customers can access and manage only their own recipients and transfers.
- Add idempotency keys to [transfer creation](app.py#L90). If a transfer was saved before a timeout, retrying with the same key would return the original transfer.
