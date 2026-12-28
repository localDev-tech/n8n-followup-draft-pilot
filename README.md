# Follow-up draft pilot

An offline n8n workflow that turns synthetic missed calls and form submissions into reviewable follow-up drafts and proposed calendar slots. It uses a simple budget threshold for demonstration. It does not send messages, use an AI model, reserve real appointments or connect to a CRM.

## Run locally

With Node.js installed, run:

```powershell
node build.cjs
node --test planner.test.cjs
```

Import `workflow.json` into n8n and run the manual trigger. The final node produces one item per input. The sample includes a duplicate and a lead that needs further qualification.

## Scope

The planner checks duplicate IDs within one batch and avoids proposing the same instant twice in that batch. A production implementation needs durable idempotency, verified contact consent, real calendar availability and atomic booking, timezone handling, credentials, monitoring and an approved outbound messaging policy. A human must review every draft.

The generated code and workflow structure are tested locally. The workflow has not been executed in an n8n instance as part of this check.
