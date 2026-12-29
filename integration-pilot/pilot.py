"""Local follow-up integration demonstrator. All delivery is simulated."""
import argparse
import contextlib
import datetime as dt
import hashlib
import hmac
import json
import os
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from availability import preview


def instant(value):
    if not isinstance(value, str):
        raise ValueError("An ISO timestamp with an explicit offset is required")
    parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Timestamp must include an offset")
    return parsed.astimezone(dt.timezone.utc).isoformat()


def now():
    return dt.datetime.now(dt.timezone.utc)


class Store:
    def __init__(self, path):
        self.path = str(path)
        with self.connection() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS events (
                    id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL,
                    source TEXT NOT NULL, consent INTEGER NOT NULL,
                    qualified INTEGER NOT NULL, status TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS slots (
                    at TEXT PRIMARY KEY, event_id TEXT UNIQUE);
                CREATE TABLE IF NOT EXISTS outbox (
                    event_id TEXT PRIMARY KEY, slot TEXT NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 0, status TEXT NOT NULL);
            """)

    @contextlib.contextmanager
    def connection(self):
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            yield db
        finally:
            db.close()

    @contextlib.contextmanager
    def transaction(self):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                yield db
                db.execute("COMMIT")
            except Exception:
                db.execute("ROLLBACK")
                raise

    def add_slot(self, at):
        at = instant(at)
        if at <= now().isoformat():
            raise ValueError("Slot must be in the future")
        with self.transaction() as db:
            db.execute("INSERT OR IGNORE INTO slots(at) VALUES (?)", (at,))
        return {"slot": at}

    def ingest(self, event):
        if not isinstance(event, dict):
            raise ValueError("Event must be an object")
        key = event.get("id")
        source = event.get("source")
        consent = event.get("consent")
        qualified = event.get("qualified")
        if not isinstance(key, str) or not key.strip() or len(key) > 128:
            raise ValueError("A short stable event id is required")
        if source not in ("missed_call", "form") or type(consent) is not bool or type(qualified) is not bool:
            raise ValueError("Valid source and boolean consent and qualification are required")
        key = key.strip()
        fingerprint = hashlib.sha256(json.dumps(
            [source, consent, qualified], separators=(",", ":")).encode()).hexdigest()
        with self.transaction() as db:
            existing = db.execute("SELECT fingerprint,status FROM events WHERE id=?", (key,)).fetchone()
            if existing:
                if existing["fingerprint"] != fingerprint:
                    raise ValueError("Conflicting event id")
                return {"id": key, "status": existing["status"], "duplicate": True}
            status = "review" if consent and qualified else "needs_review"
            db.execute("INSERT INTO events VALUES (?,?,?,?,?,?)",
                       (key, fingerprint, source, consent, qualified, status))
            return {"id": key, "status": status, "duplicate": False}

    def approve(self, key, at=None):
        if not isinstance(key, str) or not key.strip() or len(key) > 128:
            raise ValueError("A valid event id is required")
        requested = instant(at) if at is not None else None
        with self.transaction() as db:
            event = db.execute("SELECT * FROM events WHERE id=?", (key,)).fetchone()
            if not event:
                raise ValueError("Unknown event")
            existing = db.execute("SELECT slot,status FROM outbox WHERE event_id=?", (key,)).fetchone()
            if existing:
                if requested and existing["slot"] != requested:
                    raise ValueError("Event already has a different slot")
                return {"id": key, **dict(existing)}
            if event["status"] == "cancelled":
                raise ValueError("Cancelled events cannot be approved")
            if not event["consent"] or not event["qualified"]:
                raise ValueError("Consent and qualification required")
            if requested:
                slot = db.execute("SELECT at FROM slots WHERE event_id IS NULL AND at>? AND at=?",
                                  (now().isoformat(), requested)).fetchone()
            else:
                slot = db.execute("SELECT at FROM slots WHERE event_id IS NULL AND at>? ORDER BY at LIMIT 1",
                                  (now().isoformat(),)).fetchone()
            if not slot:
                raise ValueError("No future slots available")
            db.execute("UPDATE slots SET event_id=? WHERE at=?", (key, slot["at"]))
            db.execute("INSERT INTO outbox(event_id,slot,status) VALUES (?,?,'pending')", (key, slot["at"]))
            db.execute("UPDATE events SET status='approved' WHERE id=?", (key,))
            return {"id": key, "slot": slot["at"], "status": "pending"}

    def cancel(self, key, reason):
        if not isinstance(key, str) or not key.strip() or len(key) > 128:
            raise ValueError("A valid event id is required")
        if reason not in ("reply", "opt_out"):
            raise ValueError("Cancellation reason must be reply or opt_out")
        with self.transaction() as db:
            event = db.execute("SELECT status FROM events WHERE id=?", (key,)).fetchone()
            if not event:
                raise ValueError("Unknown event")
            item = db.execute("SELECT status FROM outbox WHERE event_id=?", (key,)).fetchone()
            if item and item["status"] == "delivered":
                return {"id": key, "status": "already_delivered"}
            db.execute("UPDATE events SET status='cancelled' WHERE id=?", (key,))
            db.execute("UPDATE outbox SET status='cancelled' WHERE event_id=?", (key,))
            db.execute("UPDATE slots SET event_id=NULL WHERE event_id=?", (key,))
            return {"id": key, "status": "cancelled", "reason": reason}

    def simulate_delivery(self, key, fail=False):
        if not isinstance(key, str) or not key.strip() or len(key) > 128:
            raise ValueError("A valid event id is required")
        with self.transaction() as db:
            item = db.execute("SELECT * FROM outbox WHERE event_id=?", (key,)).fetchone()
            if not item:
                raise ValueError("Approval required")
            if item["status"] == "cancelled":
                return {"id": key, "status": "cancelled", "attempts": item["attempts"]}
            if item["status"] == "delivered":
                return {"id": key, "status": "delivered", "attempts": item["attempts"]}
            attempts = item["attempts"] + 1
            status = "retry" if fail else "delivered"
            db.execute("UPDATE outbox SET attempts=?,status=? WHERE event_id=?", (attempts, status, key))
            return {"id": key, "status": status, "attempts": attempts}

    def review_queue(self):
        with self.connection() as db:
            return [dict(row) for row in db.execute(
                "SELECT id,source,consent,qualified,status FROM events WHERE status IN ('review','needs_review') ORDER BY id")]


def make_server(store, port, token, approval_token):
    if not token or not approval_token or token == approval_token:
        raise ValueError("Distinct service and approval tokens are required")
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def respond(self, code, data):
            body = json.dumps(data).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            expected = approval_token if self.path in ("/approve", "/review") else token
            if not hmac.compare_digest(self.headers.get("Authorization", "").encode(), ("Bearer " + expected).encode()):
                return self.respond(401, {"error": "Unauthorized"})
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 8192:
                    raise ValueError("Invalid request size")
                data = json.loads(self.rfile.read(size))
                if not isinstance(data, dict):
                    raise ValueError("JSON object required")
                if self.path == "/events":
                    result = store.ingest(data)
                elif self.path == "/slots":
                    result = store.add_slot(data.get("at"))
                elif self.path == "/availability-preview":
                    result = {"slots": preview(data.get("date"), data.get("start"), data.get("end"),
                                               data.get("timezone"), data.get("minutes"))}
                elif self.path == "/approve":
                    result = store.approve(data.get("id"), data.get("at"))
                elif self.path == "/review":
                    result = {"events": store.review_queue()}
                elif self.path == "/simulate-delivery":
                    result = store.simulate_delivery(data.get("id"), data.get("fail") is True)
                elif self.path == "/cancel":
                    result = store.cancel(data.get("id"), data.get("reason"))
                else:
                    return self.respond(404, {"error": "Unknown route"})
                self.respond(200, result)
            except (ValueError, TypeError, json.JSONDecodeError) as exc:
                self.respond(400, {"error": str(exc)})
    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", type=Path, default=Path("pilot.sqlite3"))
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    token = os.environ.get("PILOT_TOKEN")
    approval_token = os.environ.get("PILOT_APPROVAL_TOKEN")
    if not token or not approval_token or token == approval_token:
        parser.error("Set distinct private PILOT_TOKEN and PILOT_APPROVAL_TOKEN values before starting")
    with make_server(Store(args.db), args.port, token, approval_token) as server:
        server.serve_forever()
