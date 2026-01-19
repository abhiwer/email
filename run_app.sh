#!/bin/bash
set -e
echo "This script will run the mail server application."
echo "It will start the database, backend and frontend."

echo "---"
echo "Step 1: Checking the database"
echo "Ensure PostgreSQL is running locally and matches DATABASE_URL in mail_server/.env."
echo "---"

echo "Step 2: Starting the backend services"
echo "This will start FastAPI, inbound SMTP, IMAP, and the outbound worker."
cd mail_server/fastapi_api
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python3 -m app.main &
python3 -m app.services.inbound_smtp &
python3 -m app.services.imap_server &
python3 -m app.services.outbound_worker &
cd ../..
echo "---"

echo "Step 3: Installing frontend dependencies"
echo "This will install the dependencies for the frontend application."
cd mail_server/frontend
npm install
echo "---"

echo "Step 4: Starting the frontend"
echo "This will start the frontend development server."
npm run dev
