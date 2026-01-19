import { Link, useParams, useNavigate } from 'react-router-dom';
import { LogOut, MailPlus, ShieldCheck } from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import clsx from 'clsx';
import { useQuery } from '@tanstack/react-query';
import { getMailboxes } from '../../lib/api';

export function Sidebar() {
  const { mailboxId } = useParams();
  const { logout, user, token } = useAuth();
  const navigate = useNavigate();

  const mailboxesQuery = useQuery({
    queryKey: ['mailboxes'],
    queryFn: () => getMailboxes(token ?? ''),
    enabled: Boolean(token),
  });

  return (
    <div className="flex h-screen w-72 flex-col border-r border-[#eadccc] bg-[#fbf5eb] text-[#4b4b56]">
      <div className="flex h-16 items-center px-6 border-b border-[#e6ddcf] bg-[#fbf5eb]">
        <div className="flex items-center gap-3 font-display text-[#2b2b33] text-[22px]">
          <div className="h-9 w-9 rounded-xl bg-gradient-to-br from-[#ff8a5a] via-[#ff9b56] to-[#ffb45f] flex items-center justify-center shadow-lg shadow-[#ff9b56]/30">
            {/* <span className="text-[#1b1b22] font-semibold">R</span> */}
          </div>
          CyberMail
        </div>
      </div>

      <div className="px-6 pt-5">
        <button
          onClick={() => navigate('/compose')}
          className="flex h-11 w-full items-center justify-center gap-2 rounded-lg border border-[#e0d5c6] bg-[#f6eee0] px-4 text-xs font-semibold uppercase tracking-[0.3em] text-[#2b2b33] shadow-[0_10px_20px_-16px_rgba(15,23,42,0.4)] transition hover:-translate-y-0.5"
        >
          <MailPlus className="h-4 w-4" />
          Compose
        </button>
      </div>
      
      <div className="flex-1 overflow-y-auto py-6">
        <nav className="space-y-1 px-3">
          {mailboxesQuery.isLoading && (
            <div className="px-4 py-3 text-xs uppercase tracking-[0.2em] text-[#9b9baa]">
              Loading mailboxes...
            </div>
          )}
          {mailboxesQuery.isError && (
            <div className="px-4 py-3 text-xs uppercase tracking-[0.14em] text-[#b14a2f]">
              Failed to load mailboxes
            </div>
          )}
          {mailboxesQuery.data?.map((folder) => {
            const isActive = mailboxId === folder.id || (!mailboxId && folder.name.toLowerCase() === 'inbox');
            return (
              <Link
                key={folder.id}
                to={`/mail/${folder.id}`}
                className={clsx(
                  'flex items-center rounded-md px-3 py-2 text-sm font-semibold transition-all',
                  isActive
                    ? 'text-[#5a37a6] underline underline-offset-4'
                    : 'text-[#6a6a76] hover:text-[#1b1b22]'
                )}
              >
                <span className="flex-1">{folder.name}</span>
                {folder.unread_count > 0 && (
                  <span className="ml-2 rounded-full bg-[#f1e3cf] px-2 py-0.5 text-[10px] font-semibold text-[#b4572e]">
                    {folder.unread_count}
                  </span>
                )}
              </Link>
            );
          })}
        </nav>

        <div className="mt-6 px-6">
          <div className="text-[10px] font-semibold uppercase tracking-[0.3em] text-[#a09b90]">Quick Filters</div>
          <div className="mt-3 space-y-2">
            <button className="flex w-full items-center justify-between rounded-md border border-[#e6ddcf] bg-[#f7efe1] px-3 py-2 text-xs font-semibold text-[#4b4b56] transition hover:border-[#ffb780] hover:text-[#1b1b22]">
              Unread
              <span className="text-[10px] text-[#b4572e]">3</span>
            </button>
            <button className="flex w-full items-center justify-between rounded-md border border-[#e6ddcf] bg-[#f7efe1] px-3 py-2 text-xs font-semibold text-[#4b4b56] transition hover:border-[#ffb780] hover:text-[#1b1b22]">
              Flagged
              <span className="text-[10px] text-[#7a7a86]">0</span>
            </button>
          </div>
        </div>
      </div>

      <div className="border-t border-[#e6ddcf] p-4 bg-[#fbf5eb]">
        <div className="flex items-center gap-3 mb-3 px-2">
          <div className="h-8 w-8 rounded-full bg-gradient-to-tr from-[#ff8a5a] to-[#ffb45f] flex items-center justify-center text-xs font-bold text-[#1b1b22] ring-2 ring-[#f0e2d2]">
            {user?.email?.[0]?.toUpperCase() || 'U'}
          </div>
          <div className="text-sm font-medium text-[#1b1b22] truncate flex-1">{user?.email}</div>
        </div>
        <Link
          to="/security"
          className="mb-2 flex w-full items-center rounded-md border border-[#e6ddcf] bg-[#f3ecde] px-2 py-2 text-sm text-[#7a7a86] hover:bg-white/70 hover:text-[#1b1b22] transition-colors"
        >
          <ShieldCheck className="mr-2 h-4 w-4" />
          Security
        </Link>
        <button
          onClick={logout}
          className="flex w-full items-center rounded-md border border-[#e6ddcf] bg-[#f3ecde] px-2 py-2 text-sm text-[#7a7a86] hover:bg-white/70 hover:text-[#1b1b22] transition-colors"
        >
          <LogOut className="mr-2 h-4 w-4" />
          Sign out
        </button>
      </div>
    </div>
  );
}
