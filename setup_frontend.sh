#!/bin/bash
set -e

PROJECT_ROOT="mail_server"

if [ ! -d "$PROJECT_ROOT" ]; then
    echo "Error: $PROJECT_ROOT directory not found. Run setup_project.sh first."
    exit 1
fi

cd "$PROJECT_ROOT"

echo "🎨 Setting up Frontend in $PROJECT_ROOT/frontend..."

# Check for npm
if ! command -v npm &> /dev/null; then
    echo "❌ Error: 'npm' is not installed. Please install Node.js."
    exit 1
fi

# Remove existing placeholder directory to ensure clean slate
rm -rf frontend

# 1. Scaffold Vite + React + TS
echo "📦 Initializing Vite project..."
npx -y create-vite@latest frontend --template react-ts

cd frontend

# 2. Install Core Dependencies
echo "📦 Installing dependencies..."
npm install
# Runtime deps
npm install @tanstack/react-query axios react-router-dom clsx tailwind-merge lucide-react
# Dev deps
npm install -D tailwindcss postcss autoprefixer

# 3. Configure Tailwind CSS
npx tailwindcss init -p

cat > tailwind.config.js <<EOF
/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {},
  },
  plugins: [],
}
EOF

cat > src/index.css <<EOF
@tailwind base;
@tailwind components;
@tailwind utilities;

html, body, #root {
  height: 100%;
}
EOF

# 4. Create Project Structure
mkdir -p src/components/layout
mkdir -p src/components/ui
mkdir -p src/pages
mkdir -p src/hooks
mkdir -p src/api
mkdir -p src/types

# 5. Setup App Entry Point with Providers
cat > src/App.tsx <<EOF
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { BrowserRouter, Routes, Route } from 'react-router-dom';

const queryClient = new QueryClient();

function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <div className="min-h-screen bg-gray-50 text-gray-900 font-sans">
          <Routes>
            <Route path="/" element={
              <div className="flex items-center justify-center h-screen">
                <div className="text-center">
                  <h1 className="text-4xl font-bold text-blue-600 mb-4">Mail Server Frontend</h1>
                  <p className="text-gray-600">Environment Ready 🚀</p>
                </div>
              </div>
            } />
          </Routes>
        </div>
      </BrowserRouter>
    </QueryClientProvider>
  );
}

export default App;
EOF

echo "✅ Frontend Setup Complete!"
echo "----------------------------------------------------"
echo "To start the frontend:"
echo "cd mail_server/frontend && npm run dev"
echo "----------------------------------------------------"