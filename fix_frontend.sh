#!/bin/bash
set -e

# Navigate to frontend directory
if [ -d "mail_server/frontend" ]; then
    cd mail_server/frontend
elif [ -d "frontend" ]; then
    cd frontend
else
    echo "❌ Could not find frontend directory."
    exit 1
fi

echo "🔧 Fixing frontend structure..."

# Create necessary directories
mkdir -p src/components/layout
mkdir -p src/pages
mkdir -p src/hooks
mkdir -p src/types

# Move components to src/components/layout/
[ -f Sidebar.tsx ] && mv Sidebar.tsx src/components/layout/
[ -f Layout.tsx ] && mv Layout.tsx src/components/layout/
[ -f RequireAuth.tsx ] && mv RequireAuth.tsx src/components/layout/

# Move pages to src/pages/
[ -f Login.tsx ] && mv Login.tsx src/pages/
[ -f Mailbox.tsx ] && mv Mailbox.tsx src/pages/
[ -f EmailView.tsx ] && mv EmailView.tsx src/pages/

# Move hooks to src/hooks/
[ -f useAuth.tsx ] && mv useAuth.tsx src/hooks/

# Move types to src/types/
[ -f index.ts ] && mv index.ts src/types/

# Install dependencies
echo "📦 Installing dependencies..."
npm install

echo "✅ Frontend structure fixed."