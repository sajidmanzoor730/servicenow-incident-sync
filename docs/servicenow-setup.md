# Instance setup (template, unverified)

1. Create an integration role and dedicated service account on an authorized development instance. Restrict REST access and incident ACLs.
2. Add unique indexed string field u_external_id and integer u_sync_revision.
3. Configure an authenticated Scripted REST POST resource using the supplied template. Validate runtime compatibility, mandatory fields and state mappings.
4. Register the outbound event and configure the Business Rule template. The event handler must allocate revisions atomically, persist an outbound queue record, sign the exact transmitted bytes with HMAC-SHA256 using approved secret storage, and send using REST Message. Implement bounded retry and dead-letter handling before enabling it. No completed instance queue processor is included.
5. Validate creation, updates, simultaneous changes, duplicates, permissions, timeout handling and loop suppression on an authorized instance. The loopback lab is not directly reachable by ServiceNow. Use TLS and approved network connectivity.
