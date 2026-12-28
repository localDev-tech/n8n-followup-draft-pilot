"""Run a fully local synthetic HTTP demonstration with temporary storage."""
import datetime as dt
import json
import secrets
import tempfile
import threading
from pathlib import Path
from urllib.request import Request, urlopen

from pilot import Store, make_server


def main():
    service, reviewer = secrets.token_urlsafe(), secrets.token_urlsafe()
    with tempfile.TemporaryDirectory() as temp:
        server = make_server(Store(Path(temp) / "demo.db"), 0, service, reviewer)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        def post(path, data, token):
            req = Request(f"http://127.0.0.1:{server.server_port}{path}",
                          json.dumps(data).encode(),
                          {"Content-Type": "application/json", "Authorization": "Bearer " + token},
                          method="POST")
            with urlopen(req, timeout=5) as response:
                return json.load(response)
        try:
            event = {"id": "demo-call-1", "source": "missed_call", "consent": True, "qualified": True}
            slot = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=1)).isoformat()
            print("Intake:", post("/events", event, service))
            print("Repeated intake:", post("/events", event, service))
            post("/slots", {"at": slot}, service)
            print("Review queue:", post("/review", {}, reviewer))
            print("Approved:", post("/approve", {"id": event["id"]}, reviewer))
            print("Simulated failure:", post("/simulate-delivery", {"id": event["id"], "fail": True}, service))
            print("Simulated retry:", post("/simulate-delivery", {"id": event["id"]}, service))
            print("Repeated delivery:", post("/simulate-delivery", {"id": event["id"]}, service))
        finally:
            server.shutdown()
            server.server_close()
            thread.join()


if __name__ == "__main__":
    main()
