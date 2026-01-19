import { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { getMailboxes } from '../lib/api';
import { useAuth } from '../hooks/useAuth';

export default function DefaultMailbox() {
  const navigate = useNavigate();
  const { token } = useAuth();

  const mailboxesQuery = useQuery({
    queryKey: ['mailboxes'],
    queryFn: () => getMailboxes(token ?? ''),
    enabled: Boolean(token),
  });

  useEffect(() => {
    if (!mailboxesQuery.data || mailboxesQuery.data.length === 0) {
      return;
    }
    const inbox = mailboxesQuery.data.find(
      (mailbox) => mailbox.name.toLowerCase() === 'inbox'
    );
    navigate(`/mail/${inbox?.id ?? mailboxesQuery.data[0].id}`, { replace: true });
  }, [mailboxesQuery.data, navigate]);

  return (
    <div className="flex h-full items-center justify-center bg-[#f6f1ea]">
      {mailboxesQuery.isError ? (
        <div className="rounded-2xl border border-[#ffb4a5] bg-[#fff5f2] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-[#b14a2f]">
          {mailboxesQuery.error instanceof Error ? mailboxesQuery.error.message : 'Failed to load mailboxes'}
        </div>
      ) : (
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-[#ff8a5a]/40 border-t-[#ff8a5a]" />
      )}
    </div>
  );
}
