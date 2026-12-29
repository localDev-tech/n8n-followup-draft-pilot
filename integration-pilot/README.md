# Follow-up integration pilot

A local HTTP and SQLite demonstrator for missed-call and form intake. It records synthetic events, queues qualified and consented events for review, reserves a local slot atomically after approval, and simulates delivery and retries. It never sends messages or books real appointments.

## Run the demonstration

Python 3.10 or later is sufficient. From this directory run:

```powershell
python -m unittest -v
python demo.py
```

The demo starts an ephemeral loopback server and uses temporary storage and random tokens. It demonstrates duplicate intake, review, approval, a simulated failure, a successful retry and an idempotent repeat. No credentials or external services are needed.

## Run the local service

Set two distinct private tokens in the shell that starts the service.

```powershell
$env:PILOT_TOKEN = python -c "import secrets; print(secrets.token_urlsafe(32))"
$env:PILOT_APPROVAL_TOKEN = python -c "import secrets; print(secrets.token_urlsafe(32))"
python pilot.py --db pilot.sqlite3 --port 8765
```

The server binds to 127.0.0.1. Keep the approval token with the reviewer and out of the automation credential. The generated values exist only in that shell environment. Use a local secret manager for a persistent deployment.

All routes accept JSON via POST with an Authorization Bearer header.

| Route | Credential | Example body |
| --- | --- | --- |
| /events | service | `{"id":"call-1","source":"missed_call","consent":true,"qualified":true}` |
| /slots | service | `{"at":"2099-01-01T14:00:00Z"}` |
| /availability-preview | service | `{"date":"2099-01-01","start":"09:00","end":"12:00","timezone":"America/New_York","minutes":30}` |
| /review | reviewer | `{}` |
| /approve | reviewer | `{"id":"call-1","at":"2099-01-01T14:00:00Z"}` |
| /simulate-delivery | service | `{"id":"call-1","fail":true}` |
| /cancel | service | `{"id":"call-1","reason":"opt_out"}` |

After a simulated failure, repeat /simulate-delivery without fail to simulate success. Repeating a successful delivery returns the existing result. Approval requires consent, qualification and a free future slot. A repeated event ID with changed source, consent or qualification is rejected.

The optional `at` field selects a specific previously added slot. A taken or past slot is rejected, and repeating approval with the same slot is idempotent. An event already assigned a different slot is rejected. Omitting `at` selects the earliest free future slot.

The availability preview returns future proposed slots for one local working window. It skips ambiguous and nonexistent daylight-saving times and slots spanning an offset change. It does not reserve or insert slots. Review the proposals and use /slots to add approved starts to the local demonstration. Windows installations without an IANA timezone database may need the Python `tzdata` package.

The service can cancel an event on a reply or opt-out before simulated delivery. Cancellation releases its local slot and prevents subsequent delivery. If delivery has already completed, cancellation reports that outcome. The transaction serializes cancellation and simulated delivery. This is an event-level demonstration, and production needs a contact-level suppression list and provider reconciliation.

## Import into n8n

Import `n8n-ingest.json`. In the HTTP Request node, select a Header Auth credential with name `Authorization` and value `Bearer <service token>`. Keep the approval token separate. Run the manual trigger while the local service is running. The sample submits a synthetic event for review only.

For the selected-slot demonstration, import `n8n-review-slot.json` and configure its HTTP Request node with the separate reviewer Header Auth credential. First submit the sample intake and add the matching future slot using the service token. The manual trigger submits the synthetic selection for approval. This example has no live calendar connection.

The default URL assumes n8n runs on the same host as the service. A container has a different loopback address, so this URL will not reach the host from a container. Use an explicitly secured host connection appropriate to your environment if needed. Do not expose this demonstrator directly to the internet.

## Boundaries

This is a local demonstration. The caller supplies consent and qualification flags, and the slot list is a local simulation. There is no CRM, calendar provider, AI classifier, messaging provider, contact store, or real delivery. The sample was imported and executed twice with n8n 2.50.20 on Node.js 24.22.1. Both runs reached the local service, and the second did not create a duplicate event.

Production work requires verified consent and identity, provider-specific integrations, real availability and booking reconciliation, scoped credentials, access controls, monitoring, retention rules and a reviewed outbound policy. Delivery retries against a real provider need provider idempotency or reconciliation to handle uncertain outcomes.

## Optional n8n runtime verification

With Node.js 24 or later, install the pinned runtime in an ignored local directory and run the verification script.

```powershell
npm install --prefix .runtime --no-audit --no-fund --save-exact n8n@2.50.20
python verify_n8n.py
```

This creates a temporary isolated n8n database, imports separate synthetic service and reviewer credentials, executes intake twice, and checks the persisted review queue. It then executes the manual selected-slot workflow twice and verifies the local reservation. It does not use an existing n8n installation. Installation may take several minutes and considerable disk space.
