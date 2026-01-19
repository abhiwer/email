#!/bin/bash
set -e

# Navigate to frontend directory
cd /home/cyberx/top_secret/email/mail_server/frontend

echo "📦 Installing missing dependencies..."

# Install runtime dependencies
npm install @tanstack/react-query react-router-dom lucide-react clsx tailwind-merge axios

# Install dev dependencies (types)
npm install -D @types/react @types/react-dom @types/node autoprefixer postcss tailwindcss

echo "✅ Dependencies installed."
echo "🏗️  Building..."
npm run build