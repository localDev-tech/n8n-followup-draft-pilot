# Follow-up draft pilot

[Open the interactive workflow demonstration](https://followup-workflow-pilot.vercel.app/) · [Source](./showcase/index.html)

The browser demo uses fictional events and simulates review and delivery. It does not send messages or connect to customer systems.

## Tested integration example

The [Follow-up Integration Pilot](./integration-pilot/README.md) demonstrates local missed-call and form intake, durable duplicate detection, separate review approval, atomic slot reservation and simulated delivery retries. Its n8n intake workflow was imported and executed twice on n8n 2.50.20. No real messages or bookings are made.

For a small workflow pilot, use the [public inquiry form](https://github.com/localDev-tech/lead-intake-pilot/issues/new?template=pilot-inquiry.yml). Share only a fictional example and the names of the tools involved. The scope and price are agreed before work begins.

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

