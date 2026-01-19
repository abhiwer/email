const API_BASE = import.meta.env.VITE_API_URL ?? 'http://localhost:8000';

export interface LoginResponse {
  token: string;
}

export interface WebAuthnOptionsResponse {
  options: Record<string, unknown>;
}

export interface Mailbox {
  id: string;
  user_id: string;
  name: string;
  total_count: number;
  unread_count: number;
}

export interface Email {
  id: string;
  mailbox_id: string;
  sender: string;
  recipients: string[];
  subject: string | null;
  created_at: string;
  is_read: boolean;
  is_flagged: boolean;
  storage_path: string;
  preview?: string | null;
  labels?: string[];
  is_deleted?: boolean;
}

export interface Label {
  id: string;
  user_id: string;
  name: string;
  color?: string | null;
}

export interface AttachmentMetadata {
  id: number;
  filename: string;
  content_type: string;
  size: number;
  disposition: string;
  content_id?: string | null;
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  token?: string | null,
  expectText = false
): Promise<T> {
  const headers = new Headers({
    'Content-Type': 'application/json',
    ...options.headers,
  });
  if (token) {
    headers.set('Authorization', `Bearer ${token}`);
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!response.ok) {
    let message = 'Request failed';
    try {
      const data = await response.json();
      message = data.error ?? message;
    } catch {
      // ignore JSON parse failure
    }
    throw new Error(message);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  if (expectText) {
    return (await response.text()) as T;
  }

  const text = await response.text();
  if (!text) {
    return undefined as T;
  }

  return JSON.parse(text) as T;
}

export async function login(
  email: string,
  password: string,
  mfaCode?: string
): Promise<LoginResponse> {
  return request<LoginResponse>('/login', {
    method: 'POST',
    body: JSON.stringify({ email, password, mfa_code: mfaCode ?? null }),
  });
}

export async function register(email: string, password: string): Promise<void> {
  await request('/register', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
  });
}

export async function requestPasswordReset(email: string): Promise<{ reset_token?: string | null }> {
  return request('/password-reset/request', {
    method: 'POST',
    body: JSON.stringify({ email }),
  });
}

export async function confirmPasswordReset(token: string, newPassword: string): Promise<void> {
  await request('/password-reset/confirm', {
    method: 'POST',
    body: JSON.stringify({ token, new_password: newPassword }),
  });
}

export async function requestEmailVerification(email: string): Promise<{ verification_token?: string | null }> {
  return request('/email-verification/request', {
    method: 'POST',
    body: JSON.stringify({ email }),
  });
}

export async function confirmEmailVerification(token: string): Promise<void> {
  await request('/email-verification/confirm', {
    method: 'POST',
    body: JSON.stringify({ token }),
  });
}

export async function mfaSetup(token: string): Promise<{ secret: string; otpauth_uri: string }> {
  return request('/mfa/setup', {
    method: 'POST',
  }, token);
}

export async function mfaEnable(token: string, code: string): Promise<void> {
  await request('/mfa/enable', {
    method: 'POST',
    body: JSON.stringify({ code }),
  }, token);
}

export async function mfaDisable(token: string, code: string): Promise<void> {
  await request('/mfa/disable', {
    method: 'POST',
    body: JSON.stringify({ code }),
  }, token);
}

export async function webauthnRegisterOptions(token: string): Promise<WebAuthnOptionsResponse> {
  return request<WebAuthnOptionsResponse>('/webauthn/register/options', {
    method: 'POST',
  }, token);
}

export async function webauthnRegisterVerify(token: string, credential: unknown): Promise<void> {
  await request('/webauthn/register/verify', {
    method: 'POST',
    body: JSON.stringify({ credential }),
  }, token);
}

export async function webauthnLoginOptions(email: string, password: string): Promise<WebAuthnOptionsResponse> {
  return request<WebAuthnOptionsResponse>('/webauthn/login/options', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
  });
}

export async function webauthnLoginVerify(email: string, credential: unknown): Promise<LoginResponse> {
  return request<LoginResponse>('/webauthn/login/verify', {
    method: 'POST',
    body: JSON.stringify({ email, credential }),
  });
}

export async function webauthnDisable(token: string): Promise<void> {
  await request('/webauthn/disable', {
    method: 'POST',
  }, token);
}

export async function getMailboxes(token: string): Promise<Mailbox[]> {
  return request<Mailbox[]>('/api/mailboxes', {}, token);
}

export async function getEmails(token: string, mailboxId: string): Promise<Email[]> {
  return request<Email[]>(`/api/mailboxes/${mailboxId}/emails`, {}, token);
}

export async function getEmail(token: string, emailId: string): Promise<Email> {
  return request<Email>(`/api/emails/${emailId}`, {}, token);
}

export async function getEmailRaw(token: string, emailId: string): Promise<string> {
  return request<string>(`/api/emails/${emailId}/raw`, {}, token, true);
}

export async function getEmailAttachments(
  token: string,
  emailId: string
): Promise<AttachmentMetadata[]> {
  return request<AttachmentMetadata[]>(`/api/emails/${emailId}/attachments`, {}, token);
}

export async function downloadAttachment(
  token: string,
  emailId: string,
  attachmentId: number
): Promise<void> {
  const response = await fetch(`${API_BASE}/api/emails/${emailId}/attachments/${attachmentId}`, {
    headers: {
      Authorization: `Bearer ${token}`,
    },
  });

  if (!response.ok) {
    let message = 'Failed to download attachment';
    try {
      const data = await response.json();
      message = data.error ?? message;
    } catch {
      // ignore JSON parse failure
    }
    throw new Error(message);
  }

  const blob = await response.blob();
  const disposition = response.headers.get('Content-Disposition');
  const fallbackName = `attachment-${attachmentId}`;
  const filenameMatch = disposition?.match(/filename="(.+?)"/);
  const filename = filenameMatch?.[1] ?? fallbackName;
  const url = window.URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
}

export async function markEmailRead(
  token: string,
  emailId: string,
  isRead: boolean
): Promise<void> {
  await request(`/api/emails/${emailId}/read`, {
    method: 'POST',
    body: JSON.stringify({ is_read: isRead }),
  }, token);
}

export async function flagEmail(
  token: string,
  emailId: string,
  isFlagged: boolean
): Promise<void> {
  await request(`/api/emails/${emailId}/flag`, {
    method: 'POST',
    body: JSON.stringify({ is_flagged: isFlagged }),
  }, token);
}

export async function moveEmailToTrash(token: string, emailId: string): Promise<void> {
  await request(`/api/emails/${emailId}/trash`, {
    method: 'POST',
  }, token);
}

export interface OutboundPayload {
  to: string[];
  subject?: string;
  body: string;
  from?: string;
}

export async function submitOutbound(token: string, payload: OutboundPayload): Promise<void> {
  await request('/api/outbound', {
    method: 'POST',
    body: JSON.stringify(payload),
  }, token);
}

export async function listLabels(token: string): Promise<Label[]> {
  return request<Label[]>('/api/labels', {}, token);
}

export async function createLabel(token: string, name: string, color?: string): Promise<Label> {
  return request<Label>('/api/labels', {
    method: 'POST',
    body: JSON.stringify({ name, color }),
  }, token);
}

export async function updateLabel(
  token: string,
  labelId: string,
  name?: string,
  color?: string
): Promise<Label> {
  return request<Label>(`/api/labels/${labelId}`, {
    method: 'PATCH',
    body: JSON.stringify({ name, color }),
  }, token);
}

export async function deleteLabel(token: string, labelId: string): Promise<void> {
  await request(`/api/labels/${labelId}`, {
    method: 'DELETE',
  }, token);
}

export async function addLabelToEmail(
  token: string,
  labelId: string,
  emailId: string
): Promise<void> {
  await request(`/api/labels/${labelId}/emails/${emailId}`, {
    method: 'POST',
  }, token);
}

export async function removeLabelFromEmail(
  token: string,
  labelId: string,
  emailId: string
): Promise<void> {
  await request(`/api/labels/${labelId}/emails/${emailId}`, {
    method: 'DELETE',
  }, token);
}

export async function listLabelsForEmail(token: string, emailId: string): Promise<Label[]> {
  return request<Label[]>(`/api/labels/emails/${emailId}`, {}, token);
}
