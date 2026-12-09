"""Local HTTP server for the transfer API and its browser interface."""

from contextlib import closing
from decimal import Decimal, DecimalException
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import sqlite3
from urllib.parse import parse_qs, urlsplit

from database.setup import configured_database_path, connect


WEB_DIR = Path(__file__).resolve().parent / "Web"
# Serve the pages and API from one origin so the browser can use relative API URLs.
WEB_FILES = {
    "/": ("signin.html", "text/html; charset=utf-8"),
    "/signin.html": ("signin.html", "text/html; charset=utf-8"),
    "/home.html": ("home.html", "text/html; charset=utf-8"),
    "/sendmoney.html": ("sendmoney.html", "text/html; charset=utf-8"),
    "/transactionhistory.html": ("transactionhistory.html", "text/html; charset=utf-8"),
    "/transaction.html": ("transactionhistory.html", "text/html; charset=utf-8"),
    "/%23style.css": ("#style.css", "text/css; charset=utf-8"),
    "/styles.css": ("#style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/wiremit-logo.png": ("wiremit-logo.png", "image/png"),
}
STATUSES = {"PENDING", "PAID", "FAILED", "CANCELLED"}
TRANSFER_ACTIONS = {
    "approve": ("PAID", "approved"),
    "cancel": ("CANCELLED", "cancelled"),
}
MAX_ID = 2**63 - 1  # The largest integer SQLite can store in a primary key.


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def parse_amount(value):
    """Validate a USD amount and return whole cents for storage and calculation."""
    if isinstance(value, str) and re.fullmatch(r"-?[0-9]+(?:\.[0-9]{1,2})?", value):
        value = Decimal(value)
    elif type(value) is int:
        value = Decimal(value)

    if not isinstance(value, Decimal) or not value.is_finite() or value.as_tuple().exponent < -2:
        raise ApiError(HTTPStatus.BAD_REQUEST, "Enter a USD amount with up to two decimal places.")
    if not 10 <= value <= 1000:
        raise ApiError(HTTPStatus.BAD_REQUEST, "Amount must be between USD 10.00 and USD 1,000.00.")
    return int(value * 100)


def calculate_fee(amount_cents):
    """Return the 3% fee in cents, rounded half up, with a USD 2 minimum."""
    # Adding 50 before division rounds a fraction of a cent of 0.50 upward.
    return max(200, (amount_cents * 3 + 50) // 100)


def money_fields(amount_cents, fee_cents, total_cents):
    # The API boundary expresses cents as USD. Arithmetic happens before this step.
    return {"amount": amount_cents / 100, "fee": fee_cents / 100, "total": total_cents / 100}


def transfer_json(row):
    return {
        "id": row["id"],
        "customerId": row["customer_id"],
        "recipientId": row["recipient_id"],
        **money_fields(row["amount_cents"], row["fee_cents"], row["total_cents"]),
        "status": row["status"],
        # SQLite timestamps are in UTC. The Z suffix tells the browser how to read them.
        "createdAt": row["created_at"].replace(" ", "T") + "Z",
    }


def require_id(data, name):
    value = data.get(name)
    if type(value) is not int or not 1 <= value <= MAX_ID:
        raise ApiError(HTTPStatus.BAD_REQUEST, f"{name} must be a positive integer.")
    return value


def require_customer(db, customer_id, error_status=HTTPStatus.NOT_FOUND):
    if db.execute("SELECT 1 FROM customers WHERE id = ?", (customer_id,)).fetchone() is None:
        raise ApiError(error_status, "Customer does not exist.")


def create_transfer(db, data):
    customer_id = require_id(data, "customerId")
    recipient_id = require_id(data, "recipientId")
    amount_cents = parse_amount(data.get("amount"))
    fee_cents = calculate_fee(amount_cents)

    with db:
        require_customer(db, customer_id, HTTPStatus.BAD_REQUEST)
        recipient = db.execute(
            "SELECT 1 FROM recipients WHERE customer_id = ? AND id = ?", (customer_id, recipient_id)
        ).fetchone()
        if recipient is None:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Choose a recipient saved by this customer.")
        # The database supplies the initial PENDING status and the creation time.
        row = db.execute(
            """INSERT INTO transfers (customer_id, recipient_id, amount_cents, fee_cents, total_cents)
               VALUES (?, ?, ?, ?, ?) RETURNING *""",
            (customer_id, recipient_id, amount_cents, fee_cents, amount_cents + fee_cents),
        ).fetchone()
    return HTTPStatus.CREATED, transfer_json(row)


def get_transfer(db, transfer_id):
    row = db.execute("SELECT * FROM transfers WHERE id = ?", (transfer_id,)).fetchone()
    if row is None:
        raise ApiError(HTTPStatus.NOT_FOUND, "Transfer does not exist.")
    return row


def update_pending_transfer(db, transfer_id, action):
    status, action_label = TRANSFER_ACTIONS[action]
    with db:
        # Checking the status in the UPDATE lets only one action settle a pending transfer.
        row = db.execute(
            """UPDATE transfers SET status = ?
               WHERE id = ? AND status = 'PENDING' RETURNING *""",
            (status, transfer_id),
        ).fetchone()
        if row is None:
            get_transfer(db, transfer_id)  # Returns 404 when the transfer is missing.
            raise ApiError(HTTPStatus.CONFLICT, f"Only PENDING transfers can be {action_label}.")
    return transfer_json(row)


def list_transfers(db, customer_id, query):
    require_customer(db, customer_id)
    filters = query.get("status")
    sql = "SELECT * FROM transfers WHERE customer_id = ?"
    parameters = [customer_id]
    if filters is not None:
        if len(filters) != 1 or filters[0] not in STATUSES:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Use one of PENDING, PAID, FAILED or CANCELLED as status.")
        sql += " AND status = ?"
        parameters.append(filters[0])
    # Use the ID to break ties when two transfers have the same timestamp.
    sql += " ORDER BY created_at DESC, id DESC"
    return [transfer_json(row) for row in db.execute(sql, parameters)]


def single_route_id(match):
    value = int(match[1])
    if value > MAX_ID:
        raise ApiError(HTTPStatus.NOT_FOUND, "Resource does not exist.")
    return value


def reject_json_constant(value):
    raise ValueError(f"Invalid JSON constant {value}")


class RequestHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.handle_request()

    def do_POST(self):
        self.handle_request()

    def do_PATCH(self):
        self.handle_request()

    def read_json(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 1 <= length <= 16_384:
                raise ValueError("Invalid body length")
            # Decode decimal numbers directly from JSON to preserve the supplied precision.
            data = json.loads(self.rfile.read(length), parse_float=Decimal, parse_constant=reject_json_constant)
        except (ValueError, DecimalException, RecursionError) as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Send a valid JSON object in the request body.") from error
        if not isinstance(data, dict):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Send a JSON object in the request body.")
        return data

    def send_body(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def handle_request(self):
        url = urlsplit(self.path)
        if self.command == "GET" and url.path in WEB_FILES:
            filename, content_type = WEB_FILES[url.path]
            self.send_body(HTTPStatus.OK, (WEB_DIR / filename).read_bytes(), content_type)
            return

        try:
            query = parse_qs(url.query, keep_blank_values=True)
            if self.command == "GET" and url.path == "/quote":
                # The preview uses the same amount validation and fee calculation as a saved transfer.
                amounts = query.get("amount", [])
                amount_cents = parse_amount(amounts[0] if len(amounts) == 1 else None)
                fee_cents = calculate_fee(amount_cents)
                status, body = HTTPStatus.OK, money_fields(amount_cents, fee_cents, amount_cents + fee_cents)
            else:
                # Each request owns its connection, which is closed even when validation fails.
                with closing(connect(self.server.database_path)) as db:
                    status, body = self.route_database_request(db, url.path, query)
        except ApiError as error:
            status, body = error.status, {"error": str(error)}
        except sqlite3.Error as error:
            self.log_error("SQLite error: %s", error)
            status, body = HTTPStatus.SERVICE_UNAVAILABLE, {"error": "Database unavailable."}
        self.send_body(status, json.dumps(body).encode("utf-8"), "application/json; charset=utf-8")

    def route_database_request(self, db, path, query):
        if self.command == "GET" and path == "/health":
            db.execute("SELECT 1 FROM transfers LIMIT 1").fetchone()
            return HTTPStatus.OK, {"status": "ok"}
        if self.command == "GET" and path == "/customers":
            return HTTPStatus.OK, [dict(row) for row in db.execute("SELECT id, name FROM customers ORDER BY id")]
        if self.command == "POST" and path == "/transfers":
            return create_transfer(db, self.read_json())

        transfer = re.fullmatch(r"/transfers/([1-9][0-9]{0,18})(?:/(approve|cancel))?", path)
        if transfer and self.command == "GET" and not transfer[2]:
            return HTTPStatus.OK, transfer_json(get_transfer(db, single_route_id(transfer)))
        if transfer and self.command == "PATCH" and transfer[2]:
            return HTTPStatus.OK, update_pending_transfer(db, single_route_id(transfer), transfer[2])

        customer = re.fullmatch(r"/customers/([1-9][0-9]{0,18})/(recipients|transfers)", path)
        if customer and self.command == "GET":
            customer_id = single_route_id(customer)
            if customer[2] == "transfers":
                return HTTPStatus.OK, list_transfers(db, customer_id, query)
            require_customer(db, customer_id)
            recipients = db.execute(
                "SELECT id, name FROM recipients WHERE customer_id = ? ORDER BY name", (customer_id,)
            )
            return HTTPStatus.OK, [dict(row) for row in recipients]

        raise ApiError(HTTPStatus.NOT_FOUND, "Endpoint does not exist.")


class TransferServer(ThreadingHTTPServer):
    def __init__(self, address, database_path):
        self.database_path = database_path
        super().__init__(address, RequestHandler)


if __name__ == "__main__":
    host = os.environ.get("APP_HOST", "127.0.0.1")
    port = int(os.environ.get("APP_PORT", "8000"))
    with TransferServer((host, port), configured_database_path()) as server:
        print(f"Wiremit is running at http://{host}:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
