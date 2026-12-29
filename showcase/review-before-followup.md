# Why a follow-up workflow needs a review boundary

A missed call can trigger several events before anyone has decided whether to contact the caller. A form can be submitted twice. A calendar can fill while a request waits for approval. These are ordinary workflow conditions, and each changes what a follow-up system should do next.

The local follow-up pilot separates intake, approval and simulated delivery. It uses Python and SQLite for its state and an n8n workflow to submit a synthetic event. The demonstration sends no messages and makes no real calendar bookings.

## Start with a stable event ID

The intake endpoint accepts an ID, a source, a consent flag and a qualification flag. The store hashes the source and flags to recognize a repeated event. An identical retry returns the existing status. Reusing the same ID with different data raises an error so the caller can investigate the conflict.

This makes retry behavior explicit. It also reveals an important limitation. The caller supplies the flags, so a real integration must establish how consent and qualification are verified. A hash of the input cannot establish that either flag is true.

## Reserve a slot in the approval transaction

The reviewer uses a separate credential to approve an event. The store checks that the event is eligible, selects a future unreserved slot and records the reservation and outbox entry in one SQLite transaction. The transaction begins with `BEGIN IMMEDIATE`, which serializes competing writers in this local example.

Consider two approved events competing for the same slot. If selection and reservation happen in separate transactions, both can see the slot as available. Keeping the operations together prevents that race in this database. A real calendar provider requires its own availability and booking checks because other systems can change its state.

## Treat cancellation as a state transition

An opt-out or reply can arrive after approval and before delivery. The pilot cancels the pending outbox entry and releases its local slot in one transaction. A simulated delivery attempted afterward returns the cancelled state. If delivery has already completed, cancellation reports that outcome.

The distinction matters when a provider times out. A timeout alone does not establish whether the provider accepted a message. A production worker needs provider idempotency or reconciliation before retrying an uncertain send. The local simulation cannot prove that an external provider has delivered anything.

## Run the checks

From the `integration-pilot` directory, run the following commands with Python 3.10 or later.

```powershell
python -m unittest -v
python demo.py
```

The test suite covers repeated events, conflicting IDs, concurrent approvals, cancellation, retry behavior and separate HTTP roles. The demo uses a temporary local database and shows a failed simulated delivery followed by a successful retry. Review the implementation and setup notes before adapting it to a real service.

The practical design choice is to keep the approval decision visible in the state machine. That gives an operator a place to inspect exceptions and gives an integration a clear point at which to stop when consent, availability or delivery status is uncertain.

Implementation and tests are available in the [follow-up integration pilot](https://github.com/localDev-tech/n8n-followup-draft-pilot/tree/main/integration-pilot). This sample was prepared with AI assistance and checked against the local code and test output.
