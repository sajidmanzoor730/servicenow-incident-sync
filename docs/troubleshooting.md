# Troubleshooting runbook

Collect event ID, direction, revision, response code and attempt count. Do not log credentials or customer payloads.

- 401/403: check bearer token expiry, roles and ACLs. For inbound requests verify HMAC of timestamp + dot + exact body bytes and clock skew. Repair credentials before replay.
- Timeout/503: check DNS, TLS and endpoint availability. Remote processing may have succeeded; reconcile by external ID.
- 429: inspect rate limits; the current worker retries with bounded exponential delay, not Retry-After.
- Duplicate: verify event ID and payload digest; reuse IDs only for identical retries.
- Stale: compare revisions and resolve ownership before creating a new update.
- Dead letter: inspect SQLite with SELECT id, attempts, status, error FROM outbox WHERE status='dead'; reconcile remote state before an approved replay. No replay UI is implemented.
- Loop: confirm inbound updates do not create local outbox entries and integration-user suppression works in the instance.
