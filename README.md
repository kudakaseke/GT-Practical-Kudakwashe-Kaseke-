# Wiremit Transfers

A Python and SQLite demo for creating, viewing, approving, and cancelling USD transfers. I focused on API validation and data integrity so every request follows the same fee and transfer rules.

## Start the service

With Python 3.13 or newer, run these commands from the repository root.

```powershell
python -m database.setup
python app.py
```

Setup creates and seeds the database on first run. Open [127.0.0.1:8000](http://127.0.0.1:8000/) and sign in as **Kudakwashe Kaseke**. Press **Ctrl+C** to stop the server.

With Docker Compose available, `docker compose up --build` starts the app and sets up its database. Both startup methods use port `8000` by default.

## Use the app

1. Sign in as **Kudakwashe Kaseke**. Home shows **Send Money** and **Transaction History**.
2. Open **Send Money**, pick a saved recipient, and enter an amount from **USD 10.00 to USD 1,000.00**. For a valid amount, **Transfer fee** and **Total to pay** update as you type.
3. Click **Create transfer**. The confirmation shows the transfer number and total. An amount below USD 10.00 or above USD 1,000.00 shows a validation error.
4. Open **Transaction History** to see the new transfer as **Pending**. Click **Approve** to mark it **Paid** or **Cancel** to mark it **Cancelled**.

The fee is **3%**, with a **USD 2.00 minimum**, rounded to the nearest cent. The minimum makes the effective fee rate higher on small transfers.

| Amount sent | Fee | Total to pay | Effective fee rate |
| --- | --- | --- | --- |
| USD 10.00 | USD 2.00 | USD 12.00 | 20% |
| USD 50.00 | USD 2.00 | USD 52.00 | 4% |
| USD 100.00 | USD 3.00 | USD 103.00 | 3% |

## Run the tests and SQL reports

From the repository root, run these commands.

```powershell
python -m unittest discover -s tests -v
python -m database.setup --reports
```

[GitHub Actions](.github/workflows/tests.yml) also runs the tests and checks Docker startup and database seeding.

## Next improvements

- Add server-side authentication so customers can access and manage only their own recipients and transfers.
