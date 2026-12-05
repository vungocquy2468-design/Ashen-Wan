import { useCallback, useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import { AdminAccessError, getAccounts, setChatAccess } from '../api/admin';
import type { AccountFilters, AccountsPage, ManagedAccount } from '../api/admin';
import type { AuthSession } from '../api/auth';
import AdminActionsPanel from './AdminActionsPanel';
import '../styles/admin.css';

interface Props { session: AuthSession; onBack: () => void; onAccessChanged: () => void }
const date = (value: string) => new Intl.DateTimeFormat('vi-VN', { dateStyle: 'short', timeStyle: 'short' }).format(new Date(value));

export default function AdminAccountsPage({ session, onBack, onAccessChanged }: Props) {
  const [tab, setTab] = useState<'accounts' | 'actions'>('accounts');
  const [page, setPage] = useState(1);
  const [filters, setFilters] = useState<AccountFilters>({});
  const [draft, setDraft] = useState<AccountFilters>({});
  const [attempt, setAttempt] = useState(0);
  const [data, setData] = useState<AccountsPage | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState<string | null>(null);
  // Khóa cần bấm lần hai để xác nhận (kèm lý do tùy chọn); mở chat thì làm ngay.
  const [confirming, setConfirming] = useState<string | null>(null);
  const [reason, setReason] = useState('');
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const mounted = useRef(false);
  const mutation = useRef(false);
  const heading = useRef<HTMLHeadingElement>(null);
  const refreshAccess = useRef(onAccessChanged);
  refreshAccess.current = onAccessChanged;
  const accessLost = useCallback(() => refreshAccess.current(), []);
  const filtered = Boolean(filters.q || filters.provider || filters.status);

  useEffect(() => { mounted.current = true; heading.current?.focus(); return () => { mounted.current = false; }; }, []);
  useEffect(() => {
    if (tab !== 'accounts') return;
    let active = true;
    setLoading(true); setData(null); setError(''); setNotice(''); setConfirming(null);
    getAccounts(page, filters).then(result => { if (active) setData(result); }).catch(problem => {
      if (!active) return;
      setError(problem instanceof Error ? problem.message : 'Chưa tải được danh sách tài khoản.');
      if (problem instanceof AdminAccessError) refreshAccess.current();
    }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [tab, page, filters, attempt]);

  function applyFilters(event: FormEvent) {
    event.preventDefault();
    setPage(1);
    setFilters({ ...draft, q: draft.q?.trim() || undefined });
  }

  function clearFilters() { setDraft({}); setPage(1); setFilters({}); }

  function startBlock(row: ManagedAccount) { setNotice(''); setReason(''); setConfirming(row.user_id); }

  async function change(row: ManagedAccount) {
    if (mutation.current) return;
    mutation.current = true; setConfirming(null); setSaving(row.user_id); setError(''); setNotice('');
    try {
      const updated = await setChatAccess(row.user_id, !row.chat_blocked, session.csrf_token, row.chat_blocked ? undefined : reason);
      if (!mounted.current) return;
      setData(current => current && ({ ...current, items: current.items.map(item => item.user_id === updated.user_id ? updated : item) }));
      setNotice(`${updated.chat_blocked ? 'Đã khóa' : 'Đã mở'} chat cho ${updated.display_name}.`);
      if (row.user_id === session.user.user_id) refreshAccess.current();
    } catch (problem) {
      if (!mounted.current) return;
      setError(problem instanceof Error ? problem.message : 'Chưa lưu được quyền chat.');
      if (problem instanceof AdminAccessError) { setData(null); refreshAccess.current(); }
    } finally { mutation.current = false; if (mounted.current) setSaving(null); }
  }

  const summary = data ? `${data.total} tài khoản${filtered ? ' khớp bộ lọc' : ''} · Trang ${page}` : '';

  return <main className="admin-page" aria-labelledby="admin-heading">
    <header className="admin-header">
      <a className="admin-brand" href="/" aria-label="Ashen Wan — trang chat">ASHEN <strong>WAN</strong></a>
      <button type="button" onClick={onBack}>Trở lại chat</button>
    </header>
    <section className="admin-content">
      <h1 id="admin-heading" ref={heading} tabIndex={-1}>Quản lý tài khoản</h1>
      <p>Xem tài khoản, số câu hỏi và quản lý quyền chat.</p>
      <div className="admin-tabs" role="group" aria-label="Mục quản lý">
        <button type="button" aria-pressed={tab === 'accounts'} disabled={saving !== null} onClick={() => setTab('accounts')}>Tài khoản</button>
        <button type="button" aria-pressed={tab === 'actions'} disabled={saving !== null} onClick={() => setTab('actions')}>Lịch sử thao tác</button>
      </div>
      {tab === 'actions' ? <AdminActionsPanel onAccessLost={accessLost} formatDate={date} /> : <>
        <form className="admin-filters" role="search" aria-label="Lọc tài khoản" onSubmit={applyFilters}>
          <label>Tên<input type="search" maxLength={100} value={draft.q ?? ''} placeholder="Tìm theo tên"
            onChange={event => setDraft(value => ({ ...value, q: event.target.value }))} /></label>
          <label>Đăng nhập bằng<select value={draft.provider ?? ''}
            onChange={event => setDraft(value => ({ ...value, provider: (event.target.value || undefined) as AccountFilters['provider'] }))}>
            <option value="">Tất cả</option><option value="google">Google</option><option value="discord">Discord</option></select></label>
          <label>Quyền chat<select value={draft.status ?? ''}
            onChange={event => setDraft(value => ({ ...value, status: (event.target.value || undefined) as AccountFilters['status'] }))}>
            <option value="">Tất cả</option><option value="allowed">Được phép</option><option value="blocked">Đã khóa</option></select></label>
          <div className="admin-filter-actions">
            <button type="submit" disabled={saving !== null}>Lọc</button>
            <button type="button" disabled={saving !== null || (!filtered && !draft.q && !draft.provider && !draft.status)} onClick={clearFilters}>Bỏ lọc</button>
          </div>
        </form>
        <p className="admin-status" role="status">{loading ? 'Đang tải danh sách…' : notice || summary}</p>
        {error && <div className="admin-error" role="alert"><p>{error}</p>
          <button type="button" disabled={saving !== null} onClick={() => setAttempt(value => value + 1)}>Tải lại danh sách</button></div>}
        {data && <>
          {data.items.length ? <ul className="admin-accounts" aria-label="Danh sách tài khoản" aria-busy={saving !== null}>
            {data.items.map(row => <li key={row.user_id} className="admin-account">
              <div className="admin-account-name"><h2>{row.display_name}</h2>
                <p>{row.provider === 'discord' ? 'Discord' : 'Google'} · {row.role === 'admin' ? 'Quản trị viên' : 'Người dùng'}{row.user_id === session.user.user_id ? ' · Bạn' : ''}</p></div>
              <dl><div><dt>Tham gia</dt><dd><time dateTime={row.created_at}>{date(row.created_at)}</time></dd></div>
                <div><dt>Đăng nhập gần nhất</dt><dd><time dateTime={row.last_login_at}>{date(row.last_login_at)}</time></dd></div>
                <div><dt>Câu hỏi</dt><dd>Hôm nay {row.questions_today} · 7 ngày {row.questions_7d}</dd></div></dl>
              <div className="admin-chat-access"><span className={row.chat_blocked ? 'admin-blocked' : ''}>{row.chat_blocked ? 'Đã khóa chat' : 'Được phép chat'}</span>
                {row.chat_blocked
                  ? <button type="button" disabled={saving !== null} aria-label={`Mở chat cho ${row.display_name}`}
                      onClick={() => void change(row)}>{saving === row.user_id ? 'Đang lưu…' : 'Mở chat'}</button>
                  : row.role === 'admin' ? <span className="admin-protected">Quản trị viên luôn được chat</span>
                  : confirming === row.user_id ? null
                  : <button type="button" disabled={saving !== null} aria-label={`Khóa chat cho ${row.display_name}`}
                      onClick={() => startBlock(row)}>{saving === row.user_id ? 'Đang lưu…' : 'Khóa chat'}</button>}</div>
              {confirming === row.user_id && <form className="admin-confirm" aria-label={`Xác nhận khóa chat cho ${row.display_name}`}
                onSubmit={event => { event.preventDefault(); void change(row); }}>
                <label>Lý do (không bắt buộc)<input value={reason} maxLength={200} autoFocus
                  placeholder="Ví dụ: hỏi spam" onChange={event => setReason(event.target.value)} /></label>
                <button type="submit" className="admin-danger" disabled={saving !== null}>Xác nhận khóa</button>
                <button type="button" disabled={saving !== null} onClick={() => setConfirming(null)}>Hủy</button>
              </form>}
            </li>)}
          </ul> : <p className="admin-empty">{filtered ? 'Không có tài khoản khớp bộ lọc.' : 'Trang này chưa có tài khoản.'}</p>}
          {(data.total > data.page_size || page > 1) && <nav className="admin-pagination" aria-label="Phân trang tài khoản">
            <button type="button" disabled={page === 1 || saving !== null || loading} onClick={() => setPage(value => value - 1)}>Trang trước</button>
            <span>{page} / {Math.max(page, Math.ceil(data.total / data.page_size))}</span>
            <button type="button" disabled={page * data.page_size >= data.total || saving !== null || loading} onClick={() => setPage(value => value + 1)}>Trang sau</button>
          </nav>}
        </>}
      </>}
    </section>
  </main>;
}
