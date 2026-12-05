import { useEffect, useRef } from 'react';
import type { Account } from '../api/auth';
import { icon } from '../ui/icons';

interface Props {
  account: Account | null;
  available: boolean;
  busy: boolean;
  error: string;
  onAction: () => void;
  onAdmin?: () => void;
}

export default function AccountMenu({ account, available, busy, error, onAction, onAdmin }: Props) {
  const menu = useRef<HTMLDetailsElement>(null);
  const trigger = useRef<HTMLElement>(null);
  const name = account?.display_name ?? 'Người lữ hành';
  const role = account?.role === 'admin' ? 'Quản trị viên' : 'Người dùng';

  useEffect(() => { if (menu.current) menu.current.open = false; }, [available, account?.user_id]);
  useEffect(() => {
    function dismiss(event: PointerEvent) {
      if (event.target instanceof Node && menu.current && !menu.current.contains(event.target)) {
        if (menu.current.open && menu.current.contains(document.activeElement)) trigger.current?.focus({ preventScroll: true });
        menu.current.open = false;
      }
    }
    document.addEventListener('pointerdown', dismiss);
    return () => document.removeEventListener('pointerdown', dismiss);
  }, []);

  return <footer className="sidebar-foot">
    <img src={icon('homeward-bone')} alt="" width="28" height="28" />
    <div className="account-identity"><span title={name}>{name}</span>
      <small>{account ? role : 'Chế độ khách'}</small>
    </div>
    <details ref={menu} className="account-menu" onKeyDown={(event) => {
      if (event.key !== 'Escape' || !event.currentTarget.open) return;
      event.preventDefault(); event.stopPropagation();
      event.currentTarget.open = false; trigger.current?.focus();
    }} onBlur={(event) => {
      if (event.relatedTarget instanceof Node && !event.currentTarget.contains(event.relatedTarget)) {
        event.currentTarget.open = false;
      }
    }}>
      <summary ref={trigger} className="account-settings" aria-label="Cài đặt tài khoản" title="Cài đặt tài khoản"
        tabIndex={available ? 0 : -1} aria-disabled={!available || undefined} onClick={(event) => {
          if (!available) event.preventDefault();
        }}>
        <svg aria-hidden="true" viewBox="0 0 24 24"><path d="m9.5 3-.7 2.3-1.7 1L4.8 6l-2 3.5 1.6 1.8v1.4l-1.6 1.8 2 3.5 2.3-.3 1.7 1 .7 2.3h5l.7-2.3 1.7-1 2.3.3 2-3.5-1.6-1.8v-1.4l1.6-1.8-2-3.5-2.3.3-1.7-1L14.5 3Z" /><circle cx="12" cy="12" r="3" /></svg>
      </summary>
      <section className="account-popover" aria-label="Thông tin tài khoản">
        <div className="account-popover-heading"><span>Tài khoản</span><small>{account ? 'Đã đăng nhập' : 'Chế độ khách'}</small></div>
        <div className="account-popover-info">
          <strong>{name}</strong>
          {account ? <p>Vai trò <span>{role}</span></p> : <p>Đăng nhập bằng Google hoặc Discord để sử dụng tài khoản của bạn.</p>}
        </div>
        <div className="account-popover-actions">
          {account?.role === 'admin' && onAdmin && <button type="button" className="account-action" disabled={busy}
            onClick={() => { if (menu.current) menu.current.open = false; onAdmin(); }}>Quản lý tài khoản</button>}
          <button type="button" className="account-action" onClick={onAction} disabled={busy}>
            <svg aria-hidden="true" viewBox="0 0 24 24"><path d="M10 4H5v16h5m4-12 4 4-4 4m-5-4h12" /></svg>
            <span>{busy ? 'Đang đăng xuất…' : account ? 'Đăng xuất' : 'Đăng nhập'}</span>
          </button>
          {error && <p className="auth-error" role="alert">{error}</p>}
        </div>
      </section>
    </details>
  </footer>;
}
