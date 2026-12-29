"""Import and execute the sample in an isolated n8n runtime with synthetic credentials."""
import json
import os
from pathlib import Path
import secrets
import subprocess
import tempfile
import threading

from pilot import Store, make_server

ROOT = Path(__file__).resolve().parent
CLI = ROOT / ".runtime" / "node_modules" / "n8n" / "bin" / "n8n"


def main():
    if not CLI.exists():
        raise SystemExit("Install the isolated n8n runtime first. See README.md.")
    service, reviewer = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    with tempfile.TemporaryDirectory(prefix="n8n-followup-") as temp:
        temp = Path(temp)
        store = Store(temp / "pilot.db")
        server = make_server(store, 0, service, reviewer)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        env = dict(os.environ, N8N_USER_FOLDER=str(temp / "user"),
                   N8N_ENCRYPTION_KEY=secrets.token_urlsafe(32),
                   N8N_DIAGNOSTICS_ENABLED="false", N8N_VERSION_NOTIFICATIONS_ENABLED="false",
                   N8N_TEMPLATES_ENABLED="false")
        def run(*args):
            result = subprocess.run(["node", str(CLI), *args], env=env, cwd=temp,
                                    text=True, capture_output=True, timeout=180)
            if result.returncode:
                output = (result.stdout + result.stderr).replace(service, "[redacted]").replace(reviewer, "[redacted]")
                raise RuntimeError(output[-2500:])
            return result.stdout
        try:
            credential = [{"id": "PilotCredTest001", "name": "Synthetic pilot header",
                           "type": "httpHeaderAuth",
                           "data": {"name": "Authorization", "value": "Bearer " + service}},
                          {"id": "ReviewCredTest001", "name": "Synthetic review header",
                           "type": "httpHeaderAuth",
                           "data": {"name": "Authorization", "value": "Bearer " + reviewer}}]
            cred_path = temp / "credentials.json"
            cred_path.write_text(json.dumps(credential), encoding="utf-8")
            workflow = json.loads((ROOT / "n8n-ingest.json").read_text(encoding="utf-8"))
            workflow["id"] = "PilotFlowTest001"
            node = next(n for n in workflow["nodes"] if n["name"] == "Submit for review")
            node["parameters"]["url"] = f"http://127.0.0.1:{server.server_port}/events"
            node["credentials"] = {"httpHeaderAuth": {"id": "PilotCredTest001", "name": "Synthetic pilot header"}}
            flow_path = temp / "workflow.json"
            flow_path.write_text(json.dumps(workflow), encoding="utf-8")
            run("import:credentials", "--input=" + str(cred_path))
            run("import:workflow", "--input=" + str(flow_path))
            run("execute", "--id=PilotFlowTest001")
            assert len(store.review_queue()) == 1, "Workflow did not submit an event"
            run("execute", "--id=PilotFlowTest001")
            assert len(store.review_queue()) == 1, "Repeated execution duplicated the event"
            store.add_slot("2099-01-01T15:00:00Z")
            review = json.loads((ROOT / "n8n-review-slot.json").read_text(encoding="utf-8"))
            review["id"] = "ReviewFlowTest001"
            node = next(n for n in review["nodes"] if n["name"] == "Approve local slot")
            node["parameters"]["url"] = f"http://127.0.0.1:{server.server_port}/approve"
            node["credentials"] = {"httpHeaderAuth": {"id": "ReviewCredTest001", "name": "Synthetic review header"}}
            review_path = temp / "review.json"
            review_path.write_text(json.dumps(review), encoding="utf-8")
            run("import:workflow", "--input=" + str(review_path))
            run("execute", "--id=ReviewFlowTest001")
            assert len(store.review_queue()) == 0, "Reviewed event was not approved"
            assert store.approve("demo-call-1", "2099-01-01T15:00:00Z")["status"] == "pending"
            run("execute", "--id=ReviewFlowTest001")
            print("PASS: n8n intake deduplicates and manual review reserves the selected local slot.")
        finally:
            server.shutdown()
            server.server_close()
            thread.join()


if __name__ == "__main__":
    main()
