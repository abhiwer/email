import { useState } from 'react';
import { useAuth } from '../hooks/useAuth';
import {
  mfaDisable,
  mfaEnable,
  mfaSetup,
  webauthnDisable,
  webauthnRegisterOptions,
  webauthnRegisterVerify,
} from '../lib/api';
import { prepareRegistrationOptions, serializeCredential } from '../lib/webauthn';

export default function Security() {
  const { token } = useAuth();
  const [totpSecret, setTotpSecret] = useState<string | null>(null);
  const [totpUri, setTotpUri] = useState<string | null>(null);
  const [totpCode, setTotpCode] = useState('');
  const [status, setStatus] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const ensureToken = () => token ?? '';

  const handleTotpSetup = async () => {
    setStatus(null);
    setError(null);
    try {
      const response = await mfaSetup(ensureToken());
      setTotpSecret(response.secret);
      setTotpUri(response.otpauth_uri);
      setStatus('Scan the QR in your authenticator app, then enable MFA.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to start MFA setup');
    }
  };

  const handleTotpEnable = async () => {
    setStatus(null);
    setError(null);
    try {
      await mfaEnable(ensureToken(), totpCode);
      setStatus('TOTP enabled.');
      setTotpCode('');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to enable MFA');
    }
  };

  const handleTotpDisable = async () => {
    setStatus(null);
    setError(null);
    try {
      await mfaDisable(ensureToken(), totpCode);
      setStatus('TOTP disabled.');
      setTotpCode('');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to disable MFA');
    }
  };

  const handleWebauthnRegister = async () => {
    setStatus(null);
    setError(null);
    try {
      if (!window.PublicKeyCredential) {
        throw new Error('WebAuthn not supported in this browser');
      }
      const response = await webauthnRegisterOptions(ensureToken());
      const publicKey = prepareRegistrationOptions(
        response.options
      ) as PublicKeyCredentialCreationOptions;
      const credential = await navigator.credentials.create({ publicKey });
      if (!credential) {
        throw new Error('WebAuthn cancelled');
      }
      const serialized = serializeCredential(credential);
      await webauthnRegisterVerify(ensureToken(), serialized);
      setStatus('Security key registered and MFA enabled.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to register security key');
    }
  };

  const handleWebauthnDisable = async () => {
    setStatus(null);
    setError(null);
    try {
      await webauthnDisable(ensureToken());
      setStatus('Security keys removed and MFA disabled.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to disable WebAuthn');
    }
  };

  return (
    <div className="mx-auto w-full max-w-3xl px-6 py-10">
      <div className="rounded-2xl border border-[#eadccc] bg-white p-8 shadow-[0_20px_60px_-40px_rgba(15,23,42,0.4)]">
        <h1 className="text-2xl font-semibold text-[#1b1b22]">Security</h1>
        <p className="mt-2 text-sm text-[#6a6a76]">
          Manage multi-factor authentication for your account.
        </p>

        {status && (
          <div className="mt-4 rounded-md border border-[#c9def7] bg-[#eef5ff] px-3 py-2 text-xs text-[#1a4a9a]">
            {status}
          </div>
        )}
        {error && (
          <div className="mt-4 rounded-md border border-[#f6c7c2] bg-[#fef7f6] px-3 py-2 text-xs text-[#b3261e]">
            {error}
          </div>
        )}

        <div className="mt-6 space-y-6">
          <section className="rounded-xl border border-[#eadccc] bg-[#fbf5eb] p-5">
            <h2 className="text-sm font-semibold text-[#2b2b33] uppercase tracking-[0.2em]">
              Authenticator App (TOTP)
            </h2>
            <div className="mt-3 space-y-3 text-sm text-[#4b4b56]">
              <button
                type="button"
                onClick={handleTotpSetup}
                className="rounded-md border border-[#1a73e8] px-3 py-2 text-xs font-semibold text-[#1a73e8]"
              >
                Generate setup secret
              </button>
              {totpSecret && (
                <div className="rounded-md border border-[#dadce0] bg-white p-3 text-xs">
                  <div className="font-semibold text-[#3c4043]">Secret</div>
                  <div className="mt-1 font-mono text-[11px]">{totpSecret}</div>
                  {totpUri && (
                    <div className="mt-2 text-[11px] break-all">
                      {totpUri}
                    </div>
                  )}
                </div>
              )}
              <input
                type="text"
                value={totpCode}
                onChange={(event) => setTotpCode(event.target.value)}
                className="h-10 w-full rounded-md border border-[#dadce0] px-3 text-xs"
                placeholder="Enter code from authenticator"
              />
              <div className="flex flex-wrap gap-3">
                <button
                  type="button"
                  onClick={handleTotpEnable}
                  className="rounded-md bg-[#1a73e8] px-3 py-2 text-xs font-semibold text-white"
                >
                  Enable TOTP
                </button>
                <button
                  type="button"
                  onClick={handleTotpDisable}
                  className="rounded-md border border-[#dadce0] px-3 py-2 text-xs font-semibold text-[#3c4043]"
                >
                  Disable TOTP
                </button>
              </div>
            </div>
          </section>

          <section className="rounded-xl border border-[#eadccc] bg-[#fbf5eb] p-5">
            <h2 className="text-sm font-semibold text-[#2b2b33] uppercase tracking-[0.2em]">
              Security Key (WebAuthn)
            </h2>
            <div className="mt-3 space-y-3 text-sm text-[#4b4b56]">
              <button
                type="button"
                onClick={handleWebauthnRegister}
                className="rounded-md bg-[#1a73e8] px-3 py-2 text-xs font-semibold text-white"
              >
                Register security key
              </button>
              <button
                type="button"
                onClick={handleWebauthnDisable}
                className="rounded-md border border-[#dadce0] px-3 py-2 text-xs font-semibold text-[#3c4043]"
              >
                Disable WebAuthn
              </button>
              <p className="text-[11px] text-[#6a6a76]">
                Use a hardware key or platform authenticator to sign in as your second factor.
              </p>
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
