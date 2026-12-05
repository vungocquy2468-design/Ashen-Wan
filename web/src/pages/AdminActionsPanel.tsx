import { useEffect, useState } from 'react';
import { AdminAccessError, getActions } from '../api/admin';
import type { ActionsPage } from '../api/admin';

interface Props { onAccessLost: () => void; formatDate: (value: string) => string }

export default function AdminActionsPanel({ onAccessLost, formatDate }: Props) {
  const [page, setPage] = useState(1);
  const [attempt, setAttempt] = useState(0);
  const [data, setData] = useState<ActionsPage | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    setLoading(true); setData(null); setError('');
    getActions(page).then(result => { if (active) setData(result); }).catch(problem => {
      if (!active) return;
      setError(problem instanceof Error ? problem.message : 'Chưa tải được lịch sử thao tác.');
      if (problem instanceof AdminAccessError) onAccessLost();
    }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [page, attempt, onAccessLost]);

  return <>
    <p className="admin-status" role="status">{loading ? 'Đang tải lịch sử…' : data ? `${data.total} thao tác · Trang ${page}` : ''}</p>
    {error && <div className="admin-error" role="alert"><p>{error}</p>
      <button type="button" onClick={() => setAttempt(value => value + 1)}>Tải lại lịch sử</button></div>}
    {data && <>
      {data.items.length ? <ul className="admin-actions" aria-label="Lịch sử thao tác">
        {data.items.map(row => <li key={row.action_id}>
          <time dateTime={row.created_at}>{formatDate(row.created_at)}</time>
          <p><strong>{row.admin_name ?? 'Tài khoản đã xóa'}</strong>{' '}
            <span className={row.action === 'block_chat' ? 'admin-blocked' : ''}>{row.action === 'block_chat' ? 'khóa chat' : 'mở chat'}</span>{' '}
            <strong>{row.target_name ?? 'Tài khoản đã xóa'}</strong></p>
          {row.reason && <p className="admin-reason-text">Lý do: {row.reason}</p>}
        </li>)}
      </ul> : <p className="admin-empty">Chưa có thao tác nào.</p>}
      {(data.total > data.page_size || page > 1) && <nav className="admin-pagination" aria-label="Phân trang lịch sử">
        <button type="button" disabled={page === 1 || loading} onClick={() => setPage(value => value - 1)}>Trang trước</button>
        <span>{page} / {Math.max(page, Math.ceil(data.total / data.page_size))}</span>
        <button type="button" disabled={page * data.page_size >= data.total || loading} onClick={() => setPage(value => value + 1)}>Trang sau</button>
      </nav>}
    </>}
  </>;
}
