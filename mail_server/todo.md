# Project Roadmap & Todo

## 1. Backend API (FastAPI)
**Status: Core Functionality Operational**
- **Phase 1 (Done)**: Foundation (FastAPI, DB, Error Handling).
- **Phase 2 (Done)**: Authentication (JWT, Login).
- **Phase 3 (Done)**: Mailbox & Email Read Operations.
- **Phase 4 (Done)**: Email Submission (Outbound).

## 2. Mail Protocol Services (Python)
**Status: In Progress**
- **Phase 1 (Done)**: SMTP Listener.
- **Phase 2 (Done)**: IMAP Server (UID, SEARCH, SORT, STORE, EXPUNGE, APPEND, ENVELOPE/BODYSTRUCTURE).
- **Phase 3 (Done)**: Outbound Worker.

## 3. Frontend (`frontend`)
**Status: Core Functionality Operational**
- **Phase 1 (Done)**: Scaffolding (Vite, Tailwind).
- **Phase 2 (Done)**: Auth UI.
- **Phase 3 (Done)**: App Shell & Navigation.
- **Phase 4 (Done)**: Email List & Reader.
- **Phase 5 (Done)**: Composer.

## 4. Infrastructure
- [x] PostgreSQL Database
- [x] Dockerfiles for backend services (multistage builds).
- [x] Nginx Reverse Proxy configuration.
