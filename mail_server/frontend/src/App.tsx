import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { BrowserRouter, Routes, Route } from 'react-router-dom';
import { AuthProvider } from './hooks/useAuth';
import { RequireAuth } from './components/layout/RequireAuth';
import Layout from './components/layout/Layout';
import Login from './pages/Login';
import Mailbox from './pages/Mailbox';
import EmailView from './pages/EmailView';
import Compose from './pages/Compose';
import DefaultMailbox from './pages/DefaultMailbox';
import Security from './pages/Security';

const queryClient = new QueryClient();

function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <BrowserRouter>
          <div className="min-h-screen bg-[#f6f1ea] text-[#14141b] font-body">
            <Routes>
              <Route path="/login" element={<Login />} />
              
              <Route path="/" element={<RequireAuth><Layout /></RequireAuth>}>
                <Route index element={<DefaultMailbox />} />
                <Route path="mail/:mailboxId" element={<Mailbox />} />
                <Route path="message/:emailId" element={<EmailView />} />
                <Route path="compose" element={<Compose />} />
                <Route path="security" element={<Security />} />
              </Route>
            </Routes>
          </div>
        </BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  );
}

export default App
