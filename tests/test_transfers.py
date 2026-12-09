"""Test fee rules and run API requests against an isolated sample database."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.client import HTTPConnection
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from app import calculate_fee, TransferServer
from database.setup import initialize_database


class FeeTests(unittest.TestCase):
    def test_fee_examples_from_brief(self):
        # Both columns are in cents, including the USD 66.67 threshold example.
        examples = ((1000, 200), (5000, 200), (6667, 200), (10000, 300), (100000, 3000))
        for amount, expected in examples:
            with self.subTest(amount=amount):
                self.assertEqual(calculate_fee(amount), expected)

    def test_fee_rounds_to_nearest_cent(self):
        self.assertEqual(calculate_fee(6749), 202)
        self.assertEqual(calculate_fee(6750), 203)


class TransferApiTests(unittest.TestCase):
    def setUp(self):
        # An empty temporary database for each test protects the app's demo data.
        scratch = TemporaryDirectory(prefix=".test-", dir=Path(__file__).resolve().parent)
        self.addCleanup(scratch.cleanup)
        self.database_path = Path(scratch.name) / "test.sqlite3"
        initialize_database(self.database_path)
        # Port 0 lets the operating system choose a free port for the test server.
        self.server = TransferServer(("127.0.0.1", 0), self.database_path)
        self.addCleanup(self.server.server_close)
        worker = Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        worker.start()
        self.addCleanup(worker.join)
        self.addCleanup(self.server.shutdown)

    def request(self, method, path, data=None):
        body = None if data is None else json.dumps(data)
        headers = {"Content-Type": "application/json"} if body is not None else {}
        with closing(HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)) as connection:
            connection.request(method, path, body, headers)
            response = connection.getresponse()
            return response.status, json.load(response)

    def test_health_checks_database(self):
        self.assertEqual(self.request("GET", "/health"), (200, {"status": "ok"}))
        missing_file = self.database_path.with_name("missing.sqlite3")
        self.server.database_path = missing_file
        self.assertEqual(self.request("GET", "/health"), (503, {"error": "Database unavailable."}))
        self.assertFalse(missing_file.exists())

    def test_create_and_get_transfer(self):
        status, transfer = self.request("POST", "/transfers", {"customerId": 1, "recipientId": 1, "amount": 67.50})
        self.assertEqual(status, 201)
        self.assertEqual(transfer["customerId"], 1)
        self.assertEqual(transfer["recipientId"], 1)
        self.assertEqual((transfer["amount"], transfer["fee"], transfer["total"]), (67.50, 2.03, 69.53))
        self.assertEqual(transfer["status"], "PENDING")
        self.assertTrue(transfer["createdAt"].endswith("Z"))
        self.assertEqual(self.request("GET", f"/transfers/{transfer['id']}"), (200, transfer))
        self.assertEqual(self.request("GET", "/transfers/999")[0], 404)

    def test_invalid_inputs_are_rejected_without_creating_transfers(self):
        valid = {"customerId": 1, "recipientId": 1, "amount": 10}
        invalid = (
            ({"amount": 9.99}, "between"),
            ({"amount": "-5.00"}, "between USD 10.00 and USD 1,000.00"),
            ({"amount": 1000.01}, "between"),
            ({"amount": 25.001}, "decimal places"),
            ({"amount": True}, "decimal places"),
            ({"customerId": 999}, "Customer does not exist"),
            ({"recipientId": 3}, "recipient saved by this customer"),
        )
        before = self.request("GET", "/customers/1/transfers")
        for change, message in invalid:
            with self.subTest(change=change):
                status, result = self.request("POST", "/transfers", {**valid, **change})
                self.assertEqual(status, 400)
                self.assertIn(message, result["error"])
        self.assertEqual(self.request("GET", "/customers/1/transfers"), before)

    def test_cancel_only_pending(self):
        path = "/transfers/1/cancel"
        status, transfer = self.request("PATCH", path)
        self.assertEqual(status, 200)
        self.assertEqual(transfer["status"], "CANCELLED")
        self.assertEqual(self.request("GET", "/transfers/1"), (200, transfer))
        self.assertEqual(self.request("PATCH", path)[0], 409)
        self.assertEqual(self.request("PATCH", "/transfers/2/cancel")[0], 409)
        self.assertEqual(self.request("PATCH", "/transfers/999/cancel")[0], 404)

    def test_approve_only_pending(self):
        path = "/transfers/1/approve"
        status, transfer = self.request("PATCH", path)
        self.assertEqual(status, 200)
        self.assertEqual(transfer["status"], "PAID")
        self.assertEqual(self.request("GET", "/transfers/1"), (200, transfer))
        self.assertIn(transfer, self.request("GET", "/customers/1/transfers?status=PAID")[1])
        self.assertEqual(self.request("PATCH", path)[0], 409)
        self.assertEqual(self.request("PATCH", "/transfers/1/cancel")[0], 409)
        self.assertEqual(self.request("PATCH", "/transfers/6/approve")[0], 409)
        self.assertEqual(self.request("PATCH", "/transfers/999/approve")[0], 404)

    def test_concurrent_approval_and_cancellation_have_one_winner(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            approve = pool.submit(self.request, "PATCH", "/transfers/1/approve")
            cancel = pool.submit(self.request, "PATCH", "/transfers/1/cancel")
            approved, cancelled = approve.result(), cancel.result()
        self.assertEqual(sorted((approved[0], cancelled[0])), [200, 409])
        expected_status = "PAID" if approved[0] == 200 else "CANCELLED"
        self.assertEqual(self.request("GET", "/transfers/1")[1]["status"], expected_status)

    def test_concurrent_cancellations_have_one_winner(self):
        # Both requests target the same pending transfer. It can be cancelled only once.
        with ThreadPoolExecutor(max_workers=2) as pool:
            requests = [pool.submit(self.request, "PATCH", "/transfers/1/cancel") for _ in range(2)]
            self.assertEqual(sorted(task.result()[0] for task in requests), [200, 409])

    def test_list_filters_and_sorts_the_customers_transfers(self):
        status, results = self.request("GET", "/customers/1/transfers?status=PENDING")
        self.assertEqual(status, 200)
        self.assertEqual([row["id"] for row in results], [1, 3])
        self.assertTrue(all(row["status"] == "PENDING" and row["customerId"] == 1 for row in results))
        self.assertEqual(self.request("GET", "/customers/1/transfers?status=UNKNOWN")[0], 400)
        self.assertEqual(self.request("GET", "/customers/3/transfers"), (200, []))

    def test_quote_and_create_use_the_same_fee(self):
        status, quote = self.request("GET", "/quote?amount=66.67")
        self.assertEqual(status, 200)
        self.assertEqual(quote, {"amount": 66.67, "fee": 2.0, "total": 68.67})
        status, transfer = self.request("POST", "/transfers", {"customerId": 1, "recipientId": 1, "amount": "66.67"})
        self.assertEqual(status, 201)
        self.assertEqual({field: transfer[field] for field in quote}, quote)
