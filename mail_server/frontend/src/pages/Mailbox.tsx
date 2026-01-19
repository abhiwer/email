import { useParams, useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { Search, SlidersHorizontal, ArrowDownUp, Star, Tag } from 'lucide-react';
import type { Email } from '../lib/api';
import clsx from 'clsx';
import { getEmails, getMailboxes } from '../lib/api';
import { useAuth } from '../hooks/useAuth';
import { useEffect } from 'react';

export default function Mailbox() {
  const { mailboxId = 'inbox' } = useParams();
  const navigate = useNavigate();
  const { token } = useAuth();
  
  const mailboxesQuery = useQuery({
    queryKey: ['mailboxes'],
    queryFn: () => getMailboxes(token ?? ''),
    enabled: Boolean(token),
  });

  useEffect(() => {
    if (!mailboxesQuery.data || !mailboxId) {
      return;
    }
    const matchByName = mailboxesQuery.data.find(
      (mailbox) => mailbox.name.toLowerCase() === mailboxId.toLowerCase()
    );
    if (matchByName && matchByName.id !== mailboxId) {
      navigate(`/mail/${matchByName.id}`, { replace: true });
    }
  }, [mailboxesQuery.data, mailboxId, navigate]);

  const isUuid = (value: string) =>
    /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(value);

  const { data: emails, isLoading, isError, error } = useQuery({
    queryKey: ['emails', mailboxId],
    queryFn: () => getEmails(token ?? '', mailboxId),
    enabled: Boolean(token && mailboxId && isUuid(mailboxId)),
  });

  const mailboxLabel =
    mailboxesQuery.data?.find((mailbox) => mailbox.id === mailboxId)?.name ??
    'Mailbox';

  return (
    <div className="flex h-full flex-col bg-[#f6f1ea]">
      <div className="sticky top-0 z-10 border-b border-[#eadccc] bg-[#fdf9f2]/80 backdrop-blur">
        <div className="flex flex-col gap-4 px-10 py-6 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <p className="text-xs uppercase tracking-[0.3em] text-[#8a6a4e]">Mailbox</p>
            <h1 className="font-display text-3xl capitalize text-[#1b1b22]">{mailboxLabel}</h1>
            <p className="mt-1 text-sm text-[#5a5a66]">
              {emails?.length ?? 0} messages · {emails?.filter((email) => !email.is_read).length ?? 0} unread
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <div className="relative w-full sm:w-64">
              <Search className="absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-[#8a8a97]" />
              <input
                type="text"
                placeholder="Search emails..."
                className="h-12 w-full rounded-2xl border border-[#eadccc] bg-white/90 pl-11 pr-4 text-sm text-[#1b1b22] placeholder:text-[#9b9baa] shadow-[0_12px_28px_-24px_rgba(15,23,42,0.7)] transition-all focus:border-[#ff8a5a] focus:outline-none focus:ring-2 focus:ring-[#ffb780]/60"
              />
            </div>
            <button className="inline-flex h-12 items-center gap-2 rounded-2xl border border-[#eadccc] bg-white/80 px-4 text-xs font-semibold uppercase tracking-[0.2em] text-[#4b4b56] transition hover:border-[#ffb780] hover:text-[#1b1b22]">
              <SlidersHorizontal className="h-4 w-4" />
              Filter
            </button>
            <button className="inline-flex h-12 items-center gap-2 rounded-2xl border border-[#eadccc] bg-white/80 px-4 text-xs font-semibold uppercase tracking-[0.2em] text-[#4b4b56] transition hover:border-[#ffb780] hover:text-[#1b1b22]">
              <ArrowDownUp className="h-4 w-4" />
              Sort
            </button>
          </div>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto px-10 py-6">
        {isLoading ? (
          <div className="flex h-full items-center justify-center">
            <div className="h-8 w-8 animate-spin rounded-full border-2 border-[#ff8a5a]/40 border-t-[#ff8a5a]" />
          </div>
        ) : isError ? (
          <div className="rounded-2xl border border-[#ffb4a5] bg-[#fff5f2] px-4 py-3 text-xs font-semibold uppercase tracking-[0.14em] text-[#b14a2f]">
            {error instanceof Error ? error.message : 'Failed to load emails'}
          </div>
        ) : (
          <div className="rounded-3xl border border-[#f1e5d6] bg-white/85 shadow-[0_30px_60px_-38px_rgba(16,24,40,0.5)]">
            <div className="space-y-3 p-4 sm:p-6">
              {emails?.map((email: Email) => (
                <div
                  key={email.id}
                  onClick={() => navigate(`/message/${email.id}`)}
                  className={clsx(
                    "group relative flex cursor-pointer items-start gap-4 rounded-2xl border border-transparent px-6 py-5 transition-all hover:border-[#ffe1cb] hover:bg-[#fff6ea]",
                    !email.is_read && "border-[#ffe1cb] bg-[#fff1e1]"
                  )}
                >
                  {!email.is_read && (
                    <div className="absolute left-0 top-0 bottom-0 w-1 rounded-r-full bg-[#ff8a5a]" />
                  )}
                  <div className="mt-1">
                    <div
                      className={clsx(
                        "h-10 w-10 rounded-2xl flex items-center justify-center text-sm font-bold shadow-sm",
                        !email.is_read ? "bg-[#ffe1cb] text-[#ff8a5a]" : "bg-[#f2eee7] text-[#7a7a86]"
                      )}
                    >
                      {email.sender[0].toUpperCase()}
                    </div>
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-4">
                      <p className={clsx("truncate text-sm", !email.is_read ? "font-semibold text-[#1b1b22]" : "font-medium text-[#3b3b45]")}>
                        {email.sender}
                      </p>
                      <span className={clsx("text-xs whitespace-nowrap", !email.is_read ? "text-[#ff8a5a] font-semibold" : "text-[#8a8a97]")}>
                        {new Date(email.created_at).toLocaleDateString(undefined, {
                          month: 'short',
                          day: 'numeric',
                          hour: '2-digit',
                          minute: '2-digit',
                        })}
                      </span>
                    </div>
                    <p className={clsx("truncate text-sm mt-1", !email.is_read ? "font-semibold text-[#1b1b22]" : "text-[#5a5a66]")}>
                      {email.subject || 'No subject'}
                    </p>
                    <p className="truncate text-xs text-[#8a8a97] group-hover:text-[#5a5a66] transition-colors">
                      {email.preview || email.recipients?.join(', ') || 'Open to view message'}
                    </p>
                  </div>
                  <div className="hidden items-center sm:flex">
                    {email.is_flagged && (
                      <Star className="mr-3 h-4 w-4 text-yellow-500" />
                    )}
                    {email.labels && email.labels.length > 0 && (
                      <span className="mr-3 inline-flex items-center gap-1 rounded-full border border-[#eadccc] bg-white/80 px-2 py-1 text-[10px] uppercase tracking-[0.2em] text-[#8a6a4e]">
                        <Tag className="h-3 w-3" />
                        {email.labels[0]}
                        {email.labels.length > 1 ? `+${email.labels.length - 1}` : ''}
                      </span>
                    )}
                    {!email.is_read && (
                      <span className="rounded-full border border-[#ffb780] bg-[#fff6ea] px-3 py-1 text-[10px] font-semibold uppercase tracking-[0.2em] text-[#b4572e]">
                        New
                      </span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
