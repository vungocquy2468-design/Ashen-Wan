import { useEffect, useRef, useState } from 'react';
import { getAuthConfig, getSession, logout } from './api/auth';
import type { AuthSession } from './api/auth';
import ChatPage from './pages/ChatPage';
import LoginPage from './pages/LoginPage';
import AdminAccountsPage from './pages/AdminAccountsPage';

// Chọn vào với tư cách khách chỉ nhớ trong tab đang mở, giống lịch sử chat.
const GUEST_KEY = 'ashen-wan:guest';

const callbackErrors: Record<string, string> = {
  cancelled: 'Bạn đã hủy đăng nhập. Vui lòng thử lại khi sẵn sàng.',
  invalid: 'Phiên đăng nhập không hợp lệ hoặc đã hết hạn. Vui lòng thử lại.',
  unavailable: 'Dịch vụ đăng nhập tạm thời không sẵn sàng. Vui lòng thử lại.',
};

function readCallbackError(): string {
  const url = new URL(window.location.href);
  const code = url.searchParams.get('auth_error');
  if (code === null) return '';
  url.searchParams.delete('auth_error');
  history.replaceState(null, '', url.pathname + url.search + url.hash);
  return callbackErrors[code] ?? callbackErrors.invalid;
}

export default function App() {
  const [adminOpen, setAdminOpen] = useState(false);
  const [session, setSession] = useState<AuthSession | null>(null);
  const [ready, setReady] = useState(false);
  const [googleEnabled, setGoogleEnabled] = useState(false);
  const [discordEnabled, setDiscordEnabled] = useState(false);
  const [guestEnabled, setGuestEnabled] = useState(false);
  const [guest, setGuest] = useState(() => sessionStorage.getItem(GUEST_KEY) === '1');
  const [error, setError] = useState('');
  const [callbackError] = useState(readCallbackError);
  const [busy, setBusy] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const authVersion = useRef(0);
  const signingOut = useRef(false);

  useEffect(() => {
    let active = true;
    async function refresh() {
      if (signingOut.current) return;
      const version = ++authVersion.current;
      try {
        const [current, enabled] = await Promise.all([getSession(), getAuthConfig()]);
        if (active && version === authVersion.current) {
          setSession(current); setGoogleEnabled(enabled.google_enabled); setDiscordEnabled(enabled.discord_enabled);
          setGuestEnabled(enabled.guest_enabled);
          setError(''); setReady(true);
        }
      } catch {
        if (active && version === authVersion.current) {
          setError('Không thể kiểm tra phiên đăng nhập. Vui lòng thử lại.'); setReady(false);
        }
      }
    }
    void refresh();
    const onVisible = () => { if (!document.hidden) void refresh(); };
    document.addEventListener('visibilitychange', onVisible);
    return () => { active = false; document.removeEventListener('visibilitychange', onVisible); };
  }, [attempt]);

  function enterGuest(value: boolean) {
    if (value) sessionStorage.setItem(GUEST_KEY, '1'); else sessionStorage.removeItem(GUEST_KEY);
    setGuest(value);
  }

  async function signOut() {
    if (!session || busy) return;
    signingOut.current = true; ++authVersion.current;
    setBusy(true); setError('');
    try { await logout(session.csrf_token); setSession(null); setAdminOpen(false); enterGuest(false); }
    catch { setError('Chưa đăng xuất được. Vui lòng thử lại.'); }
    finally { signingOut.current = false; setBusy(false); }
  }

  const refresh = () => setAttempt(value => value + 1);
  // Khách chỉ vào chat khi server còn bật cờ; tắt cờ thì lần kiểm tra sau đưa về màn đăng nhập.
  if (ready && !session && guest && guestEnabled) return <ChatPage key="guest" account={null}
    onAccountAction={() => enterGuest(false)} accountBusy={false} accountError="" onAccessChanged={refresh} />;
  if (!ready || !session) return <LoginPage
    googleEnabled={ready && googleEnabled} discordEnabled={ready && discordEnabled} loading={!ready && !error}
    onGuest={ready && guestEnabled ? () => enterGuest(true) : undefined}
    error={error || callbackError} onRetry={error ? () => setAttempt(value => value + 1) : undefined} />;
  const showingAdmin = adminOpen && session.user.role === 'admin';
  return <div key={session.user.user_id}>
    <div hidden={showingAdmin}><ChatPage account={session.user}
      onAccountAction={() => void signOut()} accountBusy={busy} accountError={error}
      onAdmin={() => setAdminOpen(true)} onAccessChanged={refresh} /></div>
    {showingAdmin && <AdminAccountsPage session={session} onBack={() => {
      setAdminOpen(false);
      requestAnimationFrame(() => document.querySelector<HTMLElement>('.account-settings')?.focus());
    }} onAccessChanged={refresh} />}
  </div>;
}
