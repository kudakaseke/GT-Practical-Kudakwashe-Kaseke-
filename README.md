# GT-Practical-Kudakwashe-Kaseke-

## SQLite database

`database/wiremit.sqlite3` stores demo customers, saved recipients, and transfers. `schema.sql` defines the tables and rules, `seed.sql` supplies the demo records, and `queries.sql` contains the three reports.

From the repository root, run these commands in PowerShell.

```powershell
python -m database.setup
python -m database.setup --reports
```

Setup creates the database if it is missing and preserves existing records when you run it again. The reports show pending transfers older than one hour, monthly amounts and fees per customer, and customers with no transfers. Set `DB_PATH` to a new file if you want to run the reports against fresh demo data.
