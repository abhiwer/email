# FastAPI Roadmap (Gmail/Outlook Parity)

## Now (Stability + Core Features)
- [ ] Structured logging with request IDs + user context + latency.
- [ ] Centralized settings validation with environment profiles (dev/stage/prod).
- [ ] Health diagnostics for DB/SMTP/IMAP/worker with dependency checks.
- [ ] Rate limiting + abuse detection hooks.
- [x] Auth: password reset + email verification.
- [x] Auth: MFA (TOTP/WebAuthn).
- [x] Mail: pagination + filtering + sorting across endpoints.
- [x] Mail: labels/tags + folders.
- [x] Mail: threaded conversations.
- [x] Mail: attachment metadata + download endpoints.
- [ ] Services: SMTP TLS/STARTTLS + SPF/DKIM/DMARC validation.
- [ ] Outbound worker: retries + backoff + dead-letter queue.

## Next (Scale + Productivity)
- [ ] Auth: refresh tokens with rotation + revoke list.
- [ ] Auth: suspicious login detection + alerts.
- [ ] Mail: full-text search across headers + body + highlights.
- [ ] Mail: rules/filters (move, label, forward, auto-reply).
- [ ] Mail: schedule send + undo send.
- [ ] Mail: templates/canned responses + signatures.
- [ ] Mail: spam/phishing classification + quarantine.
- [ ] Services: SMTP submission with SASL auth + DSN/bounce handling.
- [ ] Services: IMAP IDLE + CONDSTORE/QRESYNC.
- [ ] Outbound: multi-provider failover + warmup controls.

## Later (Enterprise + Ecosystem)
- [ ] Auth: SSO integrations (OIDC/SAML).
- [ ] Admin: audit logs + compliance exports.
- [ ] Policies: retention rules + legal hold + eDiscovery.
- [ ] DLP rules + safe sender/block lists.
- [ ] Shared mailboxes + delegation.
- [ ] Contacts + calendar (ICS invites/RSVP).
- [ ] Offline mode + per-device session management.
