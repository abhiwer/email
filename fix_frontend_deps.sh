#!/bin/bash
set -e

# Navigate to frontend directory
cd /home/cyberx/top_secret/email/mail_server/frontend

echo "🧹 Cleaning node_modules..."
rm -rf node_modules package-lock.json

echo "📦 Installing dependencies..."
# Install React core and third-party libraries
npm install react react-dom @tanstack/react-query react-router-dom lucide-react clsx tailwind-merge axios

# Install development dependencies and types
npm install -D typescript vite @types/react @types/react-dom @types/node autoprefixer postcss tailwindcss

echo "🏗️  Building..."
npm run build
