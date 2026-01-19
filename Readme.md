This project is a local-first email stack that combines a FastAPI backend, SMTP/IMAP services, an outbound worker, and a Vite/Tailwind web UI. It aims for Gmail/Outlook-style core features while keeping the codebase approachable and hackable.

Core components:
- Backend API: FastAPI app in mail_server/fastapi_api for auth, mailboxes, email listing, and outbound submission.
- Mail services: inbound SMTP, IMAP server, and outbound worker under mail_server/fastapi_api/app/services.
- Storage: file-backed .eml storage with metadata in Postgres.
- Frontend: Vite + React + Tailwind UI in mail_server/frontend.

Key features: Implement Backend and Frontend
- Auth: registration, login, password reset, email verification, rate limiting, MFA (TOTP + WebAuthn).
- Mailboxes: list mailboxes with unread counts and sorting.
- Emails: list, read, mark read/unread, trash, and raw source download.
- Outbound: queue emails for delivery and keep a Sent copy.
- UI: login flow with verification/reset helpers, mailbox navigation, message view, compose, and a Security page for MFA setup.

Run `run_app.sh` to start Postgres checks, the backend services, and the frontend dev server.

Point the backend at the values defined in `.env` before you start anything; it sets up `DATABASE_URL`, ports, and the JWT secret that both the backend and frontend expect. For WebAuthn, also set:
- WEBAUTHN_RP_ID (defaults to DOMAIN)
- WEBAUTHN_RP_NAME (defaults to "MailServer")
- WEBAUTHN_ORIGIN (defaults to http://localhost:5173)

The FastAPI backend lives in `mail_server/fastapi_api`; run it with a venv so that the UI can call http://localhost:8000/api/.... SMTP runs on `SMTP_PORT` (default 2525) and IMAP runs on `IMAP_PORT` (default 8143).

If you want tests, install dev deps in mail_server/fastapi_api/requirements-dev.txt and run pytest in mail_server/fastapi_api.

Repository layout:
- mail_server/fastapi_api: API, auth, mail endpoints, and configuration.
- mail_server/fastapi_api/app/services: SMTP/IMAP services and outbound worker.
- mail_server/migrations: Postgres schema and migrations.
- mail_server/maildir: on-disk email storage (sent/inbox examples).
- mail_server/frontend: React UI.
- run_app.sh/start_services.sh: convenience scripts to launch everything.

API highlights (selected routes):
- POST /register, /login
- POST /password-reset/request, /password-reset/confirm
- POST /email-verification/request, /email-verification/confirm
- POST /mfa/setup, /mfa/enable, /mfa/disable
- POST /webauthn/register/options, /webauthn/register/verify
- POST /webauthn/login/options, /webauthn/login/verify, /webauthn/disable
- GET /api/mailboxes
- GET /api/mailboxes/{mailboxId}/emails
- GET /api/emails/{emailId}, /api/emails/{emailId}/raw
- POST /api/emails/{emailId}/read, /api/emails/{emailId}/trash
- POST /api/outbound
