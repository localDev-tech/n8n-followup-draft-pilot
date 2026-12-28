import concurrent.futures
import datetime as dt
import json
import secrets
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from pilot import Store, make_server


def future(hours=2):
    return (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=hours)).isoformat()


def event(key="call-1", consent=True, qualified=True):
    return {"id": key, "source": "missed_call", "consent": consent, "qualified": qualified}


class PilotTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "pilot.db"
        self.store = Store(self.path)

    def test_durable_deduplication_and_conflict(self):
        self.store.ingest(event())
        reopened = Store(self.path)
        self.assertTrue(reopened.ingest(event())["duplicate"])
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            reopened.ingest(event(consent=False))

    def test_consent_and_qualification_gate(self):
        for item in (event("a", False, True), event("b", True, False)):
            self.assertEqual(self.store.ingest(item)["status"], "needs_review")
            with self.assertRaisesRegex(ValueError, "Consent"):
                self.store.approve(item["id"])

    def test_timezone_and_unavailable_slots(self):
        with self.assertRaises(ValueError):
            self.store.add_slot("2099-01-01T10:00:00")
        with self.assertRaises(ValueError):
            self.store.add_slot("2000-01-01T10:00:00Z")
        self.store.ingest(event())
        with self.assertRaisesRegex(ValueError, "No future"):
            self.store.approve("call-1")
        at = future()
        normalized = self.store.add_slot(at)["slot"]
        self.assertEqual(self.store.approve("call-1")["slot"], normalized)

    def test_concurrent_approvals_cannot_double_book(self):
        self.store.add_slot(future())
        for key in ("a", "b"):
            self.store.ingest(event(key))
        def approve(key):
            try:
                return self.store.approve(key)["status"]
            except ValueError:
                return "unavailable"
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(approve, ("a", "b")))
        self.assertCountEqual(results, ["pending", "unavailable"])

    def test_retry_and_idempotent_delivery(self):
        self.store.ingest(event())
        self.store.add_slot(future())
        first = self.store.approve("call-1")
        self.assertEqual(self.store.approve("call-1"), first)
        self.assertEqual(self.store.simulate_delivery("call-1", True)["status"], "retry")
        result = self.store.simulate_delivery("call-1")
        self.assertEqual(result["attempts"], 2)
        self.assertEqual(self.store.simulate_delivery("call-1"), result)
        with self.assertRaises(ValueError):
            self.store.simulate_delivery("unknown")

    def test_http_role_separation(self):
        service, reviewer = secrets.token_urlsafe(), secrets.token_urlsafe()
        server = make_server(self.store, 0, service, reviewer)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        def post(path, data, token):
            req = Request(f"http://127.0.0.1:{server.server_port}{path}",
                          json.dumps(data).encode(), {"Content-Type": "application/json",
                          "Authorization": "Bearer " + token}, method="POST")
            with urlopen(req, timeout=5) as response:
                return json.load(response)
        try:
            post("/events", event(), service)
            post("/slots", {"at": future()}, service)
            with self.assertRaises(HTTPError) as error:
                post("/approve", {"id": "call-1"}, service)
            self.assertEqual(error.exception.code, 401)
            self.assertEqual(len(post("/review", {}, reviewer)["events"]), 1)
            self.assertEqual(post("/approve", {"id": "call-1"}, reviewer)["status"], "pending")
        finally:
            server.shutdown()
            server.server_close()
            thread.join()


if __name__ == "__main__":
    unittest.main()
