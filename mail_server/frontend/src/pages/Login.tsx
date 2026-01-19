import { useState } from 'react';
import { useAuth } from '../hooks/useAuth';
import { useNavigate } from 'react-router-dom';
import {
  confirmEmailVerification,
  confirmPasswordReset,
  requestEmailVerification,
  requestPasswordReset,
  webauthnLoginOptions,
  webauthnLoginVerify,
} from '../lib/api';
import { prepareAuthenticationOptions, serializeCredential } from '../lib/webauthn';

export default function Login() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [step, setStep] = useState<'email' | 'password'>('email');
  const [showPassword, setShowPassword] = useState(false);
  const [showCreateMenu, setShowCreateMenu] = useState(false);
  const [language, setLanguage] = useState('en-US');
  const { login, register, completeLogin } = useAuth();
  const navigate = useNavigate();
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [mfaCode, setMfaCode] = useState('');
  const [requiresMfa, setRequiresMfa] = useState(false);
  const [requiresWebAuthn, setRequiresWebAuthn] = useState(false);
  const [resetMode, setResetMode] = useState(false);
  const [resetToken, setResetToken] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [verificationToken, setVerificationToken] = useState('');
  const [showVerification, setShowVerification] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsLoading(true);
    setError(null);
    setStatusMessage(null);
    try {
      if (step === 'email') {
        setStep('password');
        setIsLoading(false);
        return;
      }
      if (mode === 'register') {
        await register(email, password);
        setStatusMessage('Account created. Please verify your email to sign in.');
        setMode('login');
        setShowVerification(true);
        setStep('email');
        return;
      } else {
        await login(email, password, requiresMfa ? mfaCode : undefined);
      }
      navigate('/');
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Authentication failed';
      if (message === 'MFA required') {
        setRequiresMfa(true);
      }
      if (message === 'WebAuthn required') {
        setRequiresWebAuthn(true);
      }
      if (message === 'Email not verified') {
        setShowVerification(true);
      }
      setError(message);
    } finally {
      setIsLoading(false);
    }
  };

  const handlePasswordResetRequest = async () => {
    setIsLoading(true);
    setError(null);
    setStatusMessage(null);
    try {
      const response = await requestPasswordReset(email);
      if (response?.reset_token) {
        setResetToken(response.reset_token);
      }
      setStatusMessage('Reset token issued. Enter it below to set a new password.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Password reset failed');
    } finally {
      setIsLoading(false);
    }
  };

  const handlePasswordResetConfirm = async () => {
    setIsLoading(true);
    setError(null);
    setStatusMessage(null);
    try {
      await confirmPasswordReset(resetToken, newPassword);
      setStatusMessage('Password reset complete. You can sign in now.');
      setResetMode(false);
      setNewPassword('');
      setResetToken('');
      setStep('password');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Password reset failed');
    } finally {
      setIsLoading(false);
    }
  };

  const handleVerificationRequest = async () => {
    setIsLoading(true);
    setError(null);
    setStatusMessage(null);
    try {
      const response = await requestEmailVerification(email);
      if (response?.verification_token) {
        setVerificationToken(response.verification_token);
      }
      setStatusMessage('Verification token issued. Enter it to confirm your email.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Verification request failed');
    } finally {
      setIsLoading(false);
    }
  };

  const handleVerificationConfirm = async () => {
    setIsLoading(true);
    setError(null);
    setStatusMessage(null);
    try {
      await confirmEmailVerification(verificationToken);
      setStatusMessage('Email verified. You can sign in now.');
      setShowVerification(false);
      setVerificationToken('');
      setRequiresWebAuthn(false);
      setRequiresMfa(false);
      setStep('password');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Verification failed');
    } finally {
      setIsLoading(false);
    }
  };

  const handleWebAuthnLogin = async () => {
    setIsLoading(true);
    setError(null);
    setStatusMessage(null);
    try {
      if (!window.PublicKeyCredential) {
        throw new Error('WebAuthn not supported in this browser');
      }
      const optionsResponse = await webauthnLoginOptions(email, password);
      const publicKey = prepareAuthenticationOptions(
        optionsResponse.options
      ) as PublicKeyCredentialRequestOptions;
      const credential = await navigator.credentials.get({ publicKey });
      if (!credential) {
        throw new Error('WebAuthn cancelled');
      }
      const serialized = serializeCredential(credential);
      const loginResponse = await webauthnLoginVerify(email, serialized);
      completeLogin(email, loginResponse.token);
      navigate('/');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'WebAuthn login failed');
    } finally {
      setIsLoading(false);
    }
  };

  const translations: Record<string, Record<string, string>> = {
    'en-US': {
      signIn: 'Sign in',
      createAccount: 'Create account',
      continueTo: 'to continue to CyberMail',
      emailPlaceholder: 'Email or phone',
      forgotEmail: 'Forgot email?',
      passwordPlaceholder: 'Enter your password',
      showPassword: 'Show password',
      notYourComputer: 'Not your computer? Use a private window to sign in.',
      tryAnotherWay: 'Try another way',
      signInInstead: 'Sign in instead',
      next: 'Next',
      working: 'Working',
      personalUse: 'For my personal use',
      workUse: 'For work or my business',
      help: 'Help',
      privacy: 'Privacy',
      terms: 'Terms',
      languageLabel: 'Language',
    },
    'en-GB': {
      signIn: 'Sign in',
      createAccount: 'Create account',
      continueTo: 'to continue to CyberMail',
      emailPlaceholder: 'Email or phone',
      forgotEmail: 'Forgot email?',
      passwordPlaceholder: 'Enter your password',
      showPassword: 'Show password',
      notYourComputer: 'Not your computer? Use a private window to sign in.',
      tryAnotherWay: 'Try another way',
      signInInstead: 'Sign in instead',
      next: 'Next',
      working: 'Working',
      personalUse: 'For my personal use',
      workUse: 'For work or my business',
      help: 'Help',
      privacy: 'Privacy',
      terms: 'Terms',
      languageLabel: 'Language',
    },
    'es-ES': {
      signIn: 'Iniciar sesión',
      createAccount: 'Crear cuenta',
      continueTo: 'para continuar a CyberMail',
      emailPlaceholder: 'Correo o teléfono',
      forgotEmail: '¿Olvidaste el correo?',
      passwordPlaceholder: 'Introduce tu contraseña',
      showPassword: 'Mostrar contraseña',
      notYourComputer: '¿No es tu ordenador? Usa una ventana privada para iniciar sesión.',
      tryAnotherWay: 'Probar de otra forma',
      signInInstead: 'Iniciar sesión',
      next: 'Siguiente',
      working: 'Cargando',
      personalUse: 'Para uso personal',
      workUse: 'Para trabajo o empresa',
      help: 'Ayuda',
      privacy: 'Privacidad',
      terms: 'Términos',
      languageLabel: 'Idioma',
    },
    'fr-FR': {
      signIn: 'Se connecter',
      createAccount: 'Créer un compte',
      continueTo: 'pour continuer vers CyberMail',
      emailPlaceholder: 'E-mail ou téléphone',
      forgotEmail: 'E-mail oublié ?',
      passwordPlaceholder: 'Saisissez votre mot de passe',
      showPassword: 'Afficher le mot de passe',
      notYourComputer: 'Pas votre ordinateur ? Utilisez une fenêtre privée.',
      tryAnotherWay: 'Essayer autrement',
      signInInstead: 'Se connecter',
      next: 'Suivant',
      working: 'Chargement',
      personalUse: 'Pour un usage personnel',
      workUse: 'Pour le travail ou l’entreprise',
      help: 'Aide',
      privacy: 'Confidentialité',
      terms: 'Conditions',
      languageLabel: 'Langue',
    },
    'de-DE': {
      signIn: 'Anmelden',
      createAccount: 'Konto erstellen',
      continueTo: 'um mit CyberMail fortzufahren',
      emailPlaceholder: 'E-Mail oder Telefon',
      forgotEmail: 'E-Mail vergessen?',
      passwordPlaceholder: 'Passwort eingeben',
      showPassword: 'Passwort anzeigen',
      notYourComputer: 'Nicht Ihr Computer? Verwenden Sie ein privates Fenster.',
      tryAnotherWay: 'Andere Methode',
      signInInstead: 'Anmelden',
      next: 'Weiter',
      working: 'Lädt',
      personalUse: 'Für den privaten Gebrauch',
      workUse: 'Für Arbeit oder Unternehmen',
      help: 'Hilfe',
      privacy: 'Datenschutz',
      terms: 'Nutzungsbedingungen',
      languageLabel: 'Sprache',
    },
    'hi-IN': {
      signIn: 'साइन इन',
      createAccount: 'खाता बनाएं',
      continueTo: 'CyberMail पर जारी रखने के लिए',
      emailPlaceholder: 'ईमेल या फ़ोन',
      forgotEmail: 'ईमेल भूल गए?',
      passwordPlaceholder: 'अपना पासवर्ड दर्ज करें',
      showPassword: 'पासवर्ड दिखाएं',
      notYourComputer: 'यह आपका कंप्यूटर नहीं? निजी विंडो में साइन इन करें।',
      tryAnotherWay: 'दूसरा तरीका आज़माएँ',
      signInInstead: 'साइन इन',
      next: 'आगे',
      working: 'लोड हो रहा है',
      personalUse: 'व्यक्तिगत उपयोग के लिए',
      workUse: 'काम या व्यवसाय के लिए',
      help: 'सहायता',
      privacy: 'गोपनीयता',
      terms: 'नियम',
      languageLabel: 'भाषा',
    },
    'ar': {
      signIn: 'تسجيل الدخول',
      createAccount: 'إنشاء حساب',
      continueTo: 'للمتابعة إلى CyberMail',
      emailPlaceholder: 'البريد الإلكتروني أو الهاتف',
      forgotEmail: 'هل نسيت البريد الإلكتروني؟',
      passwordPlaceholder: 'أدخل كلمة المرور',
      showPassword: 'إظهار كلمة المرور',
      notYourComputer: 'ليس جهازك؟ استخدم نافذة خاصة لتسجيل الدخول.',
      tryAnotherWay: 'جرّب طريقة أخرى',
      signInInstead: 'تسجيل الدخول',
      next: 'التالي',
      working: 'جارٍ التحميل',
      personalUse: 'للاستخدام الشخصي',
      workUse: 'للعمل أو النشاط التجاري',
      help: 'مساعدة',
      privacy: 'الخصوصية',
      terms: 'البنود',
      languageLabel: 'اللغة',
    },
  };
  const t = (key: string) => translations[language]?.[key] ?? translations['en-US'][key] ?? key;
  const isRtl = language === 'ar';

  return (
    <div
      className="relative min-h-screen bg-[#f1f4f9] text-[#1f1f1f] flex items-center justify-center"
      style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center' }}
      dir={isRtl ? 'rtl' : 'ltr'}
    >
      <div
        className="w-full max-w-5xl px-6 py-16 flex flex-col items-center"
        style={{ width: '100%', display: 'flex', alignItems: 'center' }}
      >
        <div
          className="w-full max-w-3xl rounded-2xl bg-white shadow-[0_20px_60px_-35px_rgba(15,23,42,0.5)]"
          style={{ width: '100%', maxWidth: '768px' }}
        >
          <div className="grid gap-10 p-10 md:grid-cols-[1.1fr_1.4fr] md:items-start">
            <div className="space-y-4">
              <div className="flex h-11 w-11 items-center justify-center rounded-full bg-[#f1f4f9]">
                <div className="h-6 w-6 rounded-full bg-[conic-gradient(from_120deg,_#4285F4,_#34A853,_#FBBC05,_#EA4335,_#4285F4)]" />
              </div>
              <div>
                <h1 className="text-3xl font-semibold">
                  {step === 'password' ? `Hi ${email.split('@')[0] || 'there'}` : mode === 'register' ? t('createAccount') : t('signIn')}
                </h1>
                <p className="mt-2 text-sm text-[#5f6368]">{t('continueTo')}</p>
                {step === 'password' && (
                  <button
                    type="button"
                    onClick={() => setStep('email')}
                    className="mt-3 inline-flex items-center gap-2 rounded-full border border-[#dadce0] px-3 py-1 text-xs text-[#3c4043]"
                  >
                    <span className="h-5 w-5 rounded-full bg-[#9aa0a6] text-[10px] font-semibold text-white flex items-center justify-center">
                      {email.slice(0, 1).toUpperCase() || 'U'}
                    </span>
                    {email}
                    <span className="text-[10px]">▾</span>
                  </button>
                )}
              </div>
            </div>

            <div className="space-y-6 md:self-center md:w-full">
              <form onSubmit={handleSubmit} className="space-y-5">
                {step === 'email' ? (
                  <div>
                    <input
                      type="email"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      className="h-12 w-full rounded-md border border-[#dadce0] px-3 text-sm focus:border-[#1a73e8] focus:outline-none"
                      placeholder={t('emailPlaceholder')}
                      required
                    />
                    <button
                      type="button"
                      className="mt-2 text-xs font-semibold text-[#1a73e8]"
                    >
                      {t('forgotEmail')}
                    </button>
                  </div>
                ) : (
                  <>
                    <div>
                      <input
                        type={showPassword ? 'text' : 'password'}
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                        className="h-12 w-full rounded-md border border-[#dadce0] px-3 text-sm focus:border-[#1a73e8] focus:outline-none"
                        placeholder={t('passwordPlaceholder')}
                        required
                      />
                    </div>
                    <label className="flex items-center gap-2 text-xs text-[#3c4043]">
                      <input
                        type="checkbox"
                        checked={showPassword}
                        onChange={() => setShowPassword(!showPassword)}
                        className="h-4 w-4 rounded border-[#dadce0]"
                      />
                      {t('showPassword')}
                    </label>
                  </>
                )}

                {statusMessage && (
                  <div className="rounded-md border border-[#c9def7] bg-[#eef5ff] px-3 py-2 text-xs text-[#1a4a9a]">
                    {statusMessage}
                  </div>
                )}

                {error && (
                  <div className="rounded-md border border-[#f6c7c2] bg-[#fef7f6] px-3 py-2 text-xs text-[#b3261e]">
                    {error}
                  </div>
                )}

                {step === 'email' && (
                  <p className="text-xs text-[#5f6368]">
                    {t('notYourComputer')}
                  </p>
                )}

                {step === 'password' && requiresMfa && (
                  <div>
                    <input
                      type="text"
                      value={mfaCode}
                      onChange={(e) => setMfaCode(e.target.value)}
                      className="h-12 w-full rounded-md border border-[#dadce0] px-3 text-sm focus:border-[#1a73e8] focus:outline-none"
                      placeholder="Authenticator code"
                      required
                    />
                  </div>
                )}

                <div className="flex items-center justify-between pt-2">
                  {(step === 'password' || mode === 'register') && (
                    <button
                      type="button"
                      onClick={() => setMode(mode === 'register' ? 'login' : 'register')}
                      className="text-xs font-semibold text-[#1a73e8]"
                    >
                      {step === 'password' ? t('tryAnotherWay') : t('signInInstead')}
                    </button>
                  )}
                  {step === 'email' && mode === 'login' && <span />}
                  <button
                    type="submit"
                    disabled={isLoading}
                    className="inline-flex h-10 items-center rounded-full bg-[#1a73e8] px-6 text-xs font-semibold uppercase tracking-[0.18em] text-white transition hover:bg-[#1558b0] disabled:cursor-not-allowed disabled:opacity-70"
                  >
                    {isLoading ? t('working') : t('next')}
                  </button>
                </div>
              </form>

              {step === 'password' && mode === 'login' && (
                <div className="space-y-3">
                  <button
                    type="button"
                    onClick={() => setResetMode(!resetMode)}
                    className="text-xs font-semibold text-[#1a73e8]"
                  >
                    {resetMode ? 'Hide password reset' : 'Forgot password?'}
                  </button>
                  {resetMode && (
                    <div className="space-y-3 rounded-lg border border-[#dadce0] bg-[#f8fafc] p-4 text-xs">
                      <button
                        type="button"
                        onClick={handlePasswordResetRequest}
                        className="rounded-md border border-[#1a73e8] px-3 py-2 text-[#1a73e8]"
                      >
                        Send reset token
                      </button>
                      <input
                        type="text"
                        value={resetToken}
                        onChange={(e) => setResetToken(e.target.value)}
                        className="h-10 w-full rounded-md border border-[#dadce0] px-3 text-xs"
                        placeholder="Reset token"
                      />
                      <input
                        type="password"
                        value={newPassword}
                        onChange={(e) => setNewPassword(e.target.value)}
                        className="h-10 w-full rounded-md border border-[#dadce0] px-3 text-xs"
                        placeholder="New password"
                      />
                      <button
                        type="button"
                        onClick={handlePasswordResetConfirm}
                        className="rounded-md bg-[#1a73e8] px-3 py-2 text-white"
                      >
                        Confirm reset
                      </button>
                    </div>
                  )}
                </div>
              )}

              {showVerification && (
                <div className="space-y-3 rounded-lg border border-[#dadce0] bg-[#f8fafc] p-4 text-xs">
                  <div className="font-semibold text-[#3c4043]">Email verification</div>
                  <button
                    type="button"
                    onClick={handleVerificationRequest}
                    className="rounded-md border border-[#1a73e8] px-3 py-2 text-[#1a73e8]"
                  >
                    Send verification token
                  </button>
                  <input
                    type="text"
                    value={verificationToken}
                    onChange={(e) => setVerificationToken(e.target.value)}
                    className="h-10 w-full rounded-md border border-[#dadce0] px-3 text-xs"
                    placeholder="Verification token"
                  />
                  <button
                    type="button"
                    onClick={handleVerificationConfirm}
                    className="rounded-md bg-[#1a73e8] px-3 py-2 text-white"
                  >
                    Confirm verification
                  </button>
                </div>
              )}

              {requiresWebAuthn && (
                <button
                  type="button"
                  onClick={handleWebAuthnLogin}
                  className="rounded-full border border-[#1a73e8] px-4 py-2 text-xs font-semibold text-[#1a73e8]"
                >
                  Continue with security key
                </button>
              )}

              {step === 'email' && mode === 'login' && (
                <div className="relative">
                  <button
                    type="button"
                    onClick={() => setShowCreateMenu(!showCreateMenu)}
                    className="text-xs font-semibold text-[#1a73e8]"
                  >
                    {t('createAccount')}
                  </button>
                  {showCreateMenu && (
                    <div className="absolute left-0 mt-2 w-64 rounded-lg border border-[#dadce0] bg-white py-2 text-xs text-[#3c4043] shadow-[0_12px_24px_-12px_rgba(15,23,42,0.4)]">
                      <button
                        type="button"
                        onClick={() => {
                          setMode('register');
                          setShowCreateMenu(false);
                        }}
                        className="w-full px-4 py-2 text-left hover:bg-[#f1f4f9]"
                      >
                        {t('personalUse')}
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          setMode('register');
                          setShowCreateMenu(false);
                        }}
                        className="w-full px-4 py-2 text-left hover:bg-[#f1f4f9]"
                      >
                        {t('workUse')}
                      </button>
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        </div>

        <div
          className="mt-6 flex w-full max-w-3xl items-center justify-between text-xs text-[#5f6368]"
          style={{ width: '100%', maxWidth: '768px', marginTop: '24px' }}
        >
          <label className="inline-flex items-center gap-2">
            <span className="sr-only">{t('languageLabel')}</span>
            <select
              className="rounded-md border border-[#dadce0] bg-white px-2 py-1 text-xs text-[#3c4043]"
              value={language}
              onChange={(event) => setLanguage(event.target.value)}
            >
              <option value="en-US">English (United States)</option>
              <option value="en-GB">English (United Kingdom)</option>
              <option value="es-ES">Español (España)</option>
              <option value="es-MX">Español (Latinoamérica)</option>
              <option value="fr-FR">Français</option>
              <option value="de-DE">Deutsch</option>
              <option value="it-IT">Italiano</option>
              <option value="pt-BR">Português (Brasil)</option>
              <option value="hi-IN">हिन्दी</option>
              <option value="ar">العربية</option>
              <option value="ja-JP">日本語</option>
              <option value="ko-KR">한국어</option>
              <option value="zh-CN">中文（简体）</option>
              <option value="zh-TW">中文（繁體）</option>
            </select>
          </label>
          <div className="flex gap-4">
            <button type="button">{t('help')}</button>
            <button type="button">{t('privacy')}</button>
            <button type="button">{t('terms')}</button>
          </div>
        </div>
      </div>
    </div>
  );
}
