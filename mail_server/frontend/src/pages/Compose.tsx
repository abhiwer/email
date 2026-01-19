import { useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { Send, ArrowLeft } from 'lucide-react';
import { submitOutbound } from '../lib/api';
import { useAuth } from '../hooks/useAuth';

export default function Compose() {
  const [to, setTo] = useState('');
  const [subject, setSubject] = useState('');
  const [body, setBody] = useState('');
  const [error, setError] = useState<string | null>(null);
  const { token } = useAuth();
  const navigate = useNavigate();

  const sendMutation = useMutation({
    mutationFn: () =>
      submitOutbound(token ?? '', {
        to: to.split(',').map((value) => value.trim()).filter(Boolean),
        subject: subject || undefined,
        body,
      }),
    onSuccess: () => {
      navigate('/mail/inbox');
    },
    onError: (err) => {
      setError(err instanceof Error ? err.message : 'Failed to send email');
    },
  });

  return (
    <div className="flex h-full flex-col bg-[#f6f1ea]">
      <div className="flex h-16 items-center border-b border-[#eadccc] bg-[#fdf9f2]/80 px-6">
        <button
          onClick={() => navigate(-1)}
          className="mr-4 rounded-full p-2 text-[#8a8a97] hover:bg-white/70 hover:text-[#1b1b22] transition"
        >
          <ArrowLeft className="h-5 w-5" />
        </button>
        <h1 className="text-lg font-semibold text-[#1b1b22]">Compose</h1>
      </div>

      <div className="flex-1 overflow-y-auto px-10 py-8">
        <div className="mx-auto max-w-3xl rounded-3xl border border-[#f1e5d6] bg-white/90 p-8 shadow-[0_30px_60px_-38px_rgba(16,24,40,0.5)]">
          <div className="space-y-6">
            <div>
              <label className="text-xs font-semibold uppercase tracking-[0.2em] text-[#4b4b56]">To</label>
              <input
                value={to}
                onChange={(e) => setTo(e.target.value)}
                className="mt-2 h-12 w-full rounded-2xl border border-[#eadccc] bg-white px-4 text-sm text-[#1b1b22] focus:border-[#ff8a5a] focus:outline-none focus:ring-2 focus:ring-[#ffb780]/60"
                placeholder="recipient@example.com, team@example.com"
              />
            </div>
            <div>
              <label className="text-xs font-semibold uppercase tracking-[0.2em] text-[#4b4b56]">Subject</label>
              <input
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                className="mt-2 h-12 w-full rounded-2xl border border-[#eadccc] bg-white px-4 text-sm text-[#1b1b22] focus:border-[#ff8a5a] focus:outline-none focus:ring-2 focus:ring-[#ffb780]/60"
                placeholder="Subject line"
              />
            </div>
            <div>
              <label className="text-xs font-semibold uppercase tracking-[0.2em] text-[#4b4b56]">Message</label>
              <textarea
                value={body}
                onChange={(e) => setBody(e.target.value)}
                className="mt-2 min-h-[240px] w-full rounded-2xl border border-[#eadccc] bg-white p-4 text-sm text-[#1b1b22] focus:border-[#ff8a5a] focus:outline-none focus:ring-2 focus:ring-[#ffb780]/60"
                placeholder="Write your message..."
              />
            </div>

            {error && (
              <div className="rounded-2xl border border-[#ffb4a5] bg-[#fff5f2] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-[#b14a2f]">
                {error}
              </div>
            )}

            <button
              onClick={() => sendMutation.mutate()}
              disabled={sendMutation.isPending}
              className="inline-flex h-12 items-center justify-center gap-2 rounded-2xl bg-[#1b1b22] px-5 text-sm font-semibold uppercase tracking-[0.18em] text-white shadow-[0_18px_35px_-24px_rgba(15,23,42,0.6)] transition hover:-translate-y-0.5 disabled:cursor-not-allowed disabled:opacity-70"
            >
              <Send className="h-4 w-4" />
              {sendMutation.isPending ? 'Sending' : 'Send'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
