"""Create the local SQLite database or run the brief's three reports."""

import argparse
from contextlib import closing
import os
from pathlib import Path
import sqlite3


SQL_DIR = Path(__file__).resolve().parent


def configured_database_path():
    # Compose sets DB_PATH to a file on the shared volume. Local runs default to this folder.
    return Path(os.environ.get("DB_PATH", SQL_DIR / "wiremit.sqlite3")).resolve()


def connect(path, *, create=False):
    # Opening in read/write mode keeps a missing database from becoming an empty file.
    mode = "rwc" if create else "rw"
    connection = sqlite3.connect(f"{path.resolve().as_uri()}?mode={mode}", uri=True)
    connection.row_factory = sqlite3.Row
    # SQLite applies this setting per connection, including HTTP requests.
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    schema = (SQL_DIR / "schema.sql").read_text(encoding="utf-8")
    seed = (SQL_DIR / "seed.sql").read_text(encoding="utf-8")
    with closing(connect(path, create=True)) as connection:
        # Commit schema and sample data together. Closing rolls back a failed setup.
        connection.executescript(f"BEGIN IMMEDIATE;\n{schema}\n{seed}\nCOMMIT;")


def print_reports(path):
    headings = (
        "A. Pending for more than one hour",
        "B. This month's total amounts and fees",
        "C. Customers with no transfers",
    )
    statements = (SQL_DIR / "queries.sql").read_text(encoding="utf-8")
    with closing(connect(path)) as connection:
        # Separate complete statements so SQL comments can stay beside each query.
        statement = ""
        headings = iter(headings)
        for line in statements.splitlines(keepends=True):
            statement += line
            if not sqlite3.complete_statement(statement):
                continue
            results = connection.execute(statement)
            print(f"\n{next(headings)}")
            print(" | ".join(column[0] for column in results.description))
            rows = results.fetchall()
            for row in rows:
                print(" | ".join(f"{value:.2f}" if isinstance(value, float) else str(value) for value in row))
            if not rows:
                print("(no matches)")
            statement = ""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports", action="store_true", help="Run queries.sql against the existing data")
    arguments = parser.parse_args()
    database_path = configured_database_path()
    if arguments.reports:
        print_reports(database_path)
    else:
        initialize_database(database_path)
        print(f"SQLite database ready at {database_path}")
