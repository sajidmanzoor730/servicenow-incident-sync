# Interview demonstration

Run from the repository root with Python 3.10 or newer:

    python -m unittest discover -s tests -v
    python demo.py

No external instance or credentials required. The demo injects 503 then 201, applies a reverse resolution event and closure event, rejects duplicates, and prints the final closed state. The round-trip test uses real localhost HTTP with a remote simulator.

## Explain the components

- sync.py: validates incoming events, authenticates requests, atomically persists inbox/state/outbox, sends pending events and records outcomes.
- incident_resource.js: authenticated ServiceNow upsert template with external ID and revision checks.
- outbound_event.js / enqueue.js: version changes and persist outbound events.
- dispatch.js / IncidentSyncSigner.js: scheduled delivery and timestamped HMAC template.
- tests/: verifies delivery recovery, auth, tampering, stale revisions, duplicates and closure.
- compose.yaml: local receiver and single worker sharing a persistent volume.

If asked why retries reuse event IDs: a timeout can occur after a remote write, so a retry must be recognized as the same operation. If asked why closure does not loop: inbound updates do not enqueue another outbound event. Explain that actual ServiceNow runtime validation remains unperformed.
