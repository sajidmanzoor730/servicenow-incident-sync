# Operational recovery

Inspect queue counts with `python sync.py metrics` or authenticated GET /metrics using the local bearer token. Identify dead events using SQLite:

```sql
SELECT id, attempts, error FROM outbox WHERE status='dead';
```

Before replay, reconcile the remote incident by external ID and revision, fix the underlying fault, and record authorization in your operational ticket. Then execute:

```bash
python sync.py replay OUTBOX_ID --reconciled
```

Replay resets the attempt budget but preserves the original event and identity. It does not undo remote writes. Only dead items are eligible. Keep one worker per database. Back up SQLite using its online backup API rather than copying a live WAL database. Restrict access to stored payloads and establish retention before deployment.

## Acceptance gates

- Local HTTP round trip, including ambiguous remote success and retry.
- Authentication, tampering, expired timestamps, duplicate/conflicting IDs and stale revisions.
- Permanent rejection, timeout exhaustion, persisted queue recovery and controlled replay.
- ServiceNow development instance: configure roles, fields, signer and REST Message; execute the live validation checklist separately.
