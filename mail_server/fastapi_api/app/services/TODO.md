# Services TODOs

## Now
- [ ] SMTP: TLS/STARTTLS support.
- [ ] SMTP: SPF/DKIM/DMARC checks.
- [ ] IMAP: UIDVALIDITY persistence + UIDNEXT accuracy.
- [ ] IMAP: multipart BODYSTRUCTURE and attachments.
- [ ] Outbound: retries + backoff + dead-letter.

## Next
- [ ] SMTP: submission with SASL auth + DSN/bounce handling.
- [ ] SMTP: greylisting + IP reputation tracking.
- [ ] SMTP: inbound queue + retry with backoff.
- [ ] IMAP: IDLE push + CONDSTORE/QRESYNC.
- [ ] Outbound: multi-provider failover + warmup controls.

## Later
- [ ] Outbound: per-tenant routing policies + SLA tracking.
