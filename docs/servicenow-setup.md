# ServiceNow deployment checklist

These are source templates, not an exported update set. No live instance was accessed.

1. Create a dedicated integration user and role, authenticated POST Scripted REST resource and incident ACLs; configure mandatory fields and state mappings (template defaults: new=1, in_progress=2, resolved=6, closed=7). Configure required close code, close notes and allowed transitions before testing closure.
2. Add unique indexed u_external_id and integer u_sync_revision to incident. Validate revision ownership and concurrent updates in your instance.
3. Create u_incident_sync_outbox with unique u_event_id (string), u_payload (long string), u_status (choice pending/delivered/dead), u_attempts (integer), u_due (date/time), u_last_status (integer). Restrict table access.
4. Configure before-update outbound_event.js and after-update enqueue.js; exclude dedicated integration user. Use a single scheduled dispatcher running dispatch.js. Configure named REST Message Incident Sync / deliver with an authorized HTTPS webhook endpoint.
5. Configure IncidentSyncSigner Script Include and protected secret property. Validate GlideCertificateEncryption.generateMac and byte conversion in your instance scope; replace secret retrieval with approved credential storage where required. Compare known HMAC test vectors before enabling delivery.
6. Verify incident create/update/resolve/close, mandatory resolution fields, duplicate events, simultaneous updates, timeout after remote commit, replay rejection, failed ACLs and queue recovery. Use a development instance and synthetic test incidents only.
7. Production requires atomic revision allocation across writers, durable enqueue reconciliation, worker leasing if concurrent dispatchers, secret rotation and retention controls. The templates assume one dispatcher and serialized ownership.
