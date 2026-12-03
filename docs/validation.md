# Validation matrix

CI exercises Python 3.10, 3.12 and 3.14 on Linux, macOS and Windows. Node contract tests run the ServiceNow JavaScript templates against mocked GlideRecord, role, REST Message and time APIs. Container smoke checks build the image, start the receiver, verify HTTP health and confirm the process is non-root. The existing HTTP round trip uses real localhost sockets and a remote simulator.

These tests validate logic and portability, not actual ServiceNow platform API behavior. A development instance is still needed for ACL enforcement, Glide API and signer compatibility, mandatory closure fields, actual Business Rule execution, scheduling, OAuth and network delivery. Do not claim live-instance or production certification from mocked tests.

## Live instance acceptance matrix

Record instance release, scope, test time, result and redacted evidence for each:

| Check | Required evidence |
|---|---|
| Authorized REST creation | 201 and correlated incident |
| Invalid role | 403; no write |
| Duplicate upsert | Same external ID; one record |
| Resolution and closure | Both transitions propagate to source |
| HMAC | Instance signature matches local known vector |
| Transient failure | Queue retries identical event ID |
| Permanent rejection | Queue dead-letter record |
| Loop suppression | No echo from integration-account write |
| Simultaneous edits | Document observed conflict and reconciliation |
| Restart/recovery | Pending queue survives interrupted delivery |

No live instance is connected to this repository. All live rows remain unverified.
