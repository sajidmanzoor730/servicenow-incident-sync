# ServiceNow Incident Sync

[![Tests](https://github.com/sajidmanzoor730/servicenow-incident-sync/actions/workflows/ci.yml/badge.svg)](https://github.com/sajidmanzoor730/servicenow-incident-sync/actions/workflows/ci.yml)

A personal portfolio project and local reference implementation for bidirectional incident integration using authenticated REST requests, webhooks, durable SQLite inbox/outbox processing and bounded retries. ServiceNow-side scripts are deployment templates, not a verified live connector.

## Architecture

```mermaid
flowchart LR
 L[Local event] --> A[Authenticated receiver]
 A --> D[(SQLite inbox / outbox)]
 D --> W[Retry worker]
 W --> S[ServiceNow Scripted REST]
 S --> T[Incident table]
 T --> B[Outbound Business Rule]
 B --> Q[Durable ServiceNow outbox]
 Q --> J[Scheduled dispatcher]
 J --> H[Signed webhook]
 H --> A
```

**Outbound:** Local incident events atomically persist local state and an outbox item. The worker sends the same event on retry to the Scripted REST upsert resource, keyed by external incident ID.

**Inbound:** A ServiceNow change triggers the outbound rule template. The included enqueue rule and scheduled dispatcher templates persist and deliver a signed webhook. The local receiver checks the signature, deduplicates the event and applies newer revisions without generating an echo event.

### Incident closure

ServiceNow state 6 maps to resolved and state 7 maps to closed in the supplied templates. When an incident closes, the outbound rule queues the new state and revision, the dispatcher signs and sends the event, and the source persists closed without sending an echo. A repeated closure event returns 200 without a second state change. Confirm state mappings and mandatory closure fields in the target instance.

## Quick start

Python 3.10+; no third-party dependencies.

```bash
python -m unittest discover -s tests -v
python demo.py
```

The demo executes persistence and retry logic with injected HTTP outcomes, not a live ServiceNow instance. See [sample execution logs](examples/demo.log).

For HTTP mode, configure environment variables using .env.example, then run python sync.py and python sync.py worker in separate terminals. The receiver binds to loopback by default. Alternatively run docker compose up --build after configuring .env; the host port is loopback-only. Never commit real credentials.

## Event contract

```json
{"event_id":"demo-event-1","incident_id":"demo-incident-1","short_description":"Example login issue","state":"new","revision":1}
```

| Endpoint | Authentication | Behavior |
|---|---|---|
| POST /events/local | Bearer token | Validate and enqueue |
| POST /webhooks/servicenow | X-Timestamp + X-Signature (hex HMAC-SHA256) | Deduplicate and apply |

Accepted events return 202; duplicates and stale revisions return 200. Invalid inputs or conflicting reused event IDs return 400. Invalid authentication returns 401. States are new, in_progress, resolved and closed; revisions must be positive integers.

## Failure handling

| Failure | Behavior | Troubleshooting |
|---|---|---|
| Invalid signature | Reject with 401 | Verify secret and exact bytes |
| Outbound 401/403 | Dead-letter immediately | Repair token or role |
| Timeout or network error | Retry identical event | Check connectivity; reconcile remote record |
| 408/429/5xx | Bounded exponential retry | Inspect availability and rate limits |
| Duplicate | No repeated state write | Compare event ID and digest |
| Stale revision | Ignore | Resolve ownership conflicts |
| Exhausted retry budget | Dead-letter | Inspect errors and reconcile before replay |
| Other 4xx | Dead-letter | Fix configuration or contract |

Retry delays are 2, 4, 8 and 16 seconds; maximum five attempts. The worker is single-process and offers at-least-once delivery, not exactly-once. Receiver idempotency is required after a crash or timeout. The worker adds up to one second of jitter; Retry-After is not implemented.

## Verification strategy

Regression tests cover persistent state, duplicate/conflicting events, retries, timeout exhaustion, stale revisions and authentication. HTTP tests exercise the actual receiver on an ephemeral loopback port, including signed reverse updates and tampered payload rejection. CI runs the suite and the failure-recovery demo. ServiceNow scripts are exercised in a separate mocked JavaScript contract suite, not a real ServiceNow runtime. CI also checks the Python suite across three operating systems and three Python versions, and builds and smoke-tests the non-root container. See [validation matrix](docs/validation.md) for exact boundaries and live-instance acceptance steps.

## Operational contract

The inbound signature is lowercase hex HMAC-SHA256 over ASCII Unix seconds, a dot, then the exact UTF-8 request bytes. Reject timestamps outside 300 seconds. Retry uses the same event ID but a fresh timestamp and signature. Remote HTTP redirects are rejected rather than forwarding authorization. Outbox failures are retained for operator reconciliation; do not replay blindly after a timeout.

## Operations and recovery

Authenticated GET /metrics and the local metrics command report pending, delivered and dead outbox counts. Operators can reconcile a failed event and explicitly replay it without changing its identity. See the [operations guide](docs/operations.md) for recovery commands and acceptance gates.

The network round-trip test runs both local receiver and a remote HTTP simulator: the remote accepts an event but returns 503, the worker retries the identical payload, then signed reverse updates resolve and close the local incident without creating an echo. This is a controlled local integration test, not a real ServiceNow transaction.

## Engineering decisions

SQLite transactions keep state and outbox writes atomic. Event IDs and payload digests identify identical retries versus conflicting reuse. Revision checks prevent stale updates; equal revisions are ignored, so production multi-writer conflict resolution requires explicit ownership and atomic revision allocation. Inbound writes do not enqueue a local outbound event.

## ServiceNow configuration

See [instance setup](docs/servicenow-setup.md) and [troubleshooting runbook](docs/troubleshooting.md). The Scripted REST and Business Rule scripts require instance-specific validation of roles, ACLs, field types, resolution fields, state mappings, concurrency and loop suppression.

## Repository layout

- sync.py: HTTP receiver, transactional persistence and retry worker
- demo.py: local failure/recovery simulation
- servicenow/: Scripted REST and Business Rule templates
- tests/: regression tests
- examples/: local execution logs
- docs/: setup and troubleshooting

## Project ownership

Personal portfolio project, not affiliated with ServiceNow or any employer. No open-source license is granted by this repository; contact the owner for reuse permissions.

## Security and scope

No real instance URLs, credentials or employer data are included. The receiver is local-only. Public deployment requires TLS, secret rotation, rate limiting, retention policies, worker leasing and audit controls. ServiceNow-side queue processor and signer templates are included but require live instance validation.

This repository was repurposed from an earlier project; the ServiceNow implementation was introduced in the project repurposing commit, with earlier history preserved.
