import { useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { ArrowLeft, Paperclip, Star, Trash2 } from 'lucide-react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  addLabelToEmail,
  downloadAttachment,
  flagEmail,
  getEmail,
  getEmailAttachments,
  getEmailRaw,
  listLabels,
  listLabelsForEmail,
  markEmailRead,
  moveEmailToTrash,
  removeLabelFromEmail,
} from '../lib/api';
import { useAuth } from '../hooks/useAuth';

export default function EmailView() {
  const { emailId } = useParams();
  const navigate = useNavigate();
  const { token } = useAuth();
  const queryClient = useQueryClient();

  const emailQuery = useQuery({
    queryKey: ['email', emailId],
    queryFn: () => getEmail(token ?? '', emailId ?? ''),
    enabled: Boolean(token && emailId),
  });

  const rawQuery = useQuery({
    queryKey: ['email-raw', emailId],
    queryFn: () => getEmailRaw(token ?? '', emailId ?? ''),
    enabled: Boolean(token && emailId),
  });

  const attachmentsQuery = useQuery({
    queryKey: ['email-attachments', emailId],
    queryFn: () => getEmailAttachments(token ?? '', emailId ?? ''),
    enabled: Boolean(token && emailId),
  });

  const labelsQuery = useQuery({
    queryKey: ['labels'],
    queryFn: () => listLabels(token ?? ''),
    enabled: Boolean(token),
  });

  const emailLabelsQuery = useQuery({
    queryKey: ['email-labels', emailId],
    queryFn: () => listLabelsForEmail(token ?? '', emailId ?? ''),
    enabled: Boolean(token && emailId),
  });

  const markReadMutation = useMutation({
    mutationFn: () => markEmailRead(token ?? '', emailId ?? '', true),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['emails'] });
      queryClient.invalidateQueries({ queryKey: ['mailboxes'] });
    },
  });

  const trashMutation = useMutation({
    mutationFn: () => moveEmailToTrash(token ?? '', emailId ?? ''),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['emails'] });
      queryClient.invalidateQueries({ queryKey: ['mailboxes'] });
      navigate(-1);
    },
  });

  const flagMutation = useMutation({
    mutationFn: (isFlagged: boolean) => flagEmail(token ?? '', emailId ?? '', isFlagged),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['emails'] });
    },
  });

  const toggleLabelMutation = useMutation({
    mutationFn: async ({ labelId, enabled }: { labelId: string; enabled: boolean }) => {
      if (!token || !emailId) return;
      if (enabled) {
        await addLabelToEmail(token, labelId, emailId);
      } else {
        await removeLabelFromEmail(token, labelId, emailId);
      }
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['email-labels', emailId] });
      queryClient.invalidateQueries({ queryKey: ['emails'] });
    },
  });

  useEffect(() => {
    if (emailQuery.data && !emailQuery.data.is_read) {
      markReadMutation.mutate();
    }
  }, [emailQuery.data, markReadMutation]);

  const email = emailQuery.data;
  const attachments = attachmentsQuery.data ?? [];
  const labels = labelsQuery.data ?? [];
  const emailLabels = emailLabelsQuery.data ?? [];
  const emailLabelIds = new Set(emailLabels.map((label) => label.id));

  const formatSize = (size: number) => {
    if (size < 1024) return `${size} B`;
    if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`;
    return `${(size / (1024 * 1024)).toFixed(1)} MB`;
  };

  return (
    <div className="flex h-full flex-col bg-white">
      <div className="flex h-16 items-center border-b border-gray-100 px-6 bg-white sticky top-0 z-10">
        <button 
          onClick={() => navigate(-1)}
          className="mr-4 rounded-full p-2 text-gray-400 hover:bg-gray-100 hover:text-gray-600 transition-colors"
        >
          <ArrowLeft className="h-5 w-5" />
        </button>
        <div className="flex-1 min-w-0">
          <h1 className="text-lg font-bold text-gray-900 truncate">{email?.subject || 'No subject'}</h1>
        </div>
        <button
          onClick={() => trashMutation.mutate()}
          className="ml-4 rounded-full p-2 text-gray-400 hover:bg-gray-100 hover:text-gray-600 transition-colors"
        >
          <Trash2 className="h-5 w-5" />
        </button>
        <button
          onClick={() => flagMutation.mutate(!email?.is_flagged)}
          className={`ml-2 rounded-full p-2 transition-colors ${email?.is_flagged ? 'text-yellow-500 bg-yellow-50' : 'text-gray-400 hover:bg-gray-100 hover:text-gray-600'}`}
        >
          <Star className="h-5 w-5" />
        </button>
      </div>
      <div className="flex-1 overflow-y-auto p-8">
        <div className="mx-auto max-w-3xl">
          <div className="mb-8 flex items-start justify-between">
            <div className="flex items-center">
              <div className="mr-4 h-12 w-12 rounded-full bg-gradient-to-br from-blue-500 to-indigo-600 flex items-center justify-center text-white font-bold text-lg shadow-md">
                {email?.sender?.[0]?.toUpperCase() || 'S'}
              </div>
              <div>
                <p className="font-bold text-gray-900 text-lg">{email?.sender || 'Unknown sender'}</p>
                <p className="text-sm text-gray-500 font-medium">{email?.recipients?.join(', ') || 'No recipients'}</p>
              </div>
            </div>
            <span className="text-sm text-gray-400 font-medium bg-gray-50 px-3 py-1 rounded-full">
              {email?.created_at
                ? new Date(email.created_at).toLocaleString()
                : 'Unknown time'}
            </span>
          </div>
          {labels.length > 0 && (
            <div className="mb-6 flex flex-wrap gap-2">
              {labels.map((label) => {
                const isActive = emailLabelIds.has(label.id);
                return (
                  <button
                    key={label.id}
                    onClick={() =>
                      toggleLabelMutation.mutate({ labelId: label.id, enabled: !isActive })
                    }
                    className={`rounded-full border px-3 py-1 text-xs font-semibold transition ${
                      isActive
                        ? 'border-indigo-200 bg-indigo-50 text-indigo-700'
                        : 'border-gray-200 text-gray-500 hover:border-indigo-200 hover:text-indigo-600'
                    }`}
                    style={
                      label.color
                        ? {
                            borderColor: label.color,
                            color: label.color,
                            backgroundColor: isActive ? `${label.color}1A` : undefined,
                          }
                        : undefined
                    }
                  >
                    {label.name}
                  </button>
                );
              })}
            </div>
          )}
          {attachments.length > 0 && (
            <div className="mb-6 rounded-2xl border border-gray-100 bg-gray-50 px-5 py-4">
              <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.2em] text-gray-400">
                <Paperclip className="h-4 w-4" />
                Attachments
              </div>
              <div className="mt-3 grid gap-2 sm:grid-cols-2">
                {attachments.map((attachment) => (
                  <button
                    key={attachment.id}
                    onClick={() =>
                      downloadAttachment(token ?? '', emailId ?? '', attachment.id)
                    }
                    className="flex items-center justify-between rounded-xl border border-gray-200 bg-white px-4 py-3 text-left text-sm text-gray-700 transition hover:border-indigo-200 hover:text-indigo-600"
                  >
                    <div className="min-w-0">
                      <div className="truncate font-semibold">{attachment.filename}</div>
                      <div className="text-xs text-gray-400">
                        {attachment.content_type} · {formatSize(attachment.size)}
                      </div>
                    </div>
                    <span className="text-xs font-semibold">Download</span>
                  </button>
                ))}
              </div>
            </div>
          )}
          <div className="prose prose-slate max-w-none">
            {emailQuery.isError ? (
              <p className="text-gray-600 leading-relaxed">
                {emailQuery.error instanceof Error ? emailQuery.error.message : 'Failed to load message.'}
              </p>
            ) : rawQuery.isLoading ? (
              <p className="text-gray-600 leading-relaxed">Loading message...</p>
            ) : rawQuery.isError ? (
              <p className="text-gray-600 leading-relaxed">
                {rawQuery.error instanceof Error ? rawQuery.error.message : 'Failed to load content.'}
              </p>
            ) : (
              <pre className="whitespace-pre-wrap text-sm text-gray-700">
                {rawQuery.data || 'No content available.'}
              </pre>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
