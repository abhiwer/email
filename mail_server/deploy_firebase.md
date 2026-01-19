# Firebase Hosting + Cloud Run deployment

This repo can deploy the frontend on Firebase Hosting and run the FastAPI/services on Cloud Run.

## 1) Frontend on Firebase Hosting

1. Build the frontend (from repo root):

```bash
cd mail_server/frontend
npm install
VITE_API_URL="https://YOUR_BACKEND_HOST" npm run build
```

2. Initialize Firebase Hosting (from repo root):

```bash
firebase init hosting
```

- Select this project.
- Use `mail_server/frontend/dist` as the public directory.
- Configure as a single-page app: yes.
- Do not overwrite `firebase.json`.

3. Deploy:

```bash
firebase deploy --only hosting
```

## 2) Backend on Cloud Run

Cloud Run can host the FastAPI API. SMTP/IMAP need open inbound ports, which Cloud Run does not provide, so run SMTP/IMAP on a VM (or a separate provider) if you need those services publicly.

### Build and deploy the API

```bash
gcloud builds submit --tag gcr.io/YOUR_GCP_PROJECT/mail-api -f mail_server/Dockerfile.backend mail_server
gcloud run deploy mail-api --image gcr.io/YOUR_GCP_PROJECT/mail-api --region YOUR_REGION --port 8000
```

### Suggested environment variables for Cloud Run

Set these in the Cloud Run service:

- `DATABASE_URL`
- `JWT_SECRET`
- `DOMAIN`
- `STORAGE_ROOT=/app/maildir`
- `OUTBOUND_MODE=relay` (or `direct` if you have a public MTA host)
- `OUTBOUND_SMTP_HOST`/`OUTBOUND_SMTP_PORT` if relaying

## 3) Optional: Worker on Cloud Run (background)

Cloud Run is HTTP-only, so long-running workers are better on a VM or Cloud Run Jobs.

### Cloud Run Jobs example

```bash
gcloud builds submit --tag gcr.io/YOUR_GCP_PROJECT/mail-worker -f mail_server/Dockerfile.backend mail_server
gcloud run jobs create mail-worker --image gcr.io/YOUR_GCP_PROJECT/mail-worker --region YOUR_REGION --command python --args -m,app.services.outbound_worker
```

## 4) SMTP/IMAP services

These require open ports 25/587 and 143/993. Run them on a VM or a provider that allows inbound TCP on those ports.

## Notes

- Firebase Hosting only serves static assets. It cannot run the FastAPI server.
- Make sure your `VITE_API_URL` matches the Cloud Run URL.
