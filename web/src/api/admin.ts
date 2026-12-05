export interface ManagedAccount {
  user_id: string;
  display_name: string;
  provider: 'google' | 'discord';
  role: 'user' | 'admin';
  chat_blocked: boolean;
  created_at: string;
  last_login_at: string;
}
export interface AccountsPage { items: ManagedAccount[]; total: number; page: number; page_size: number }

export class AdminAccessError extends Error {}

function account(value: unknown): ManagedAccount {
  const row = value as Partial<ManagedAccount> | null;
  if (!row || typeof row.user_id !== 'string' || !/^[1-9][0-9]*$/.test(row.user_id)
    || typeof row.display_name !== 'string' || !row.display_name.trim()
    || !['google', 'discord'].includes(row.provider ?? '') || !['user', 'admin'].includes(row.role ?? '')
    || typeof row.chat_blocked !== 'boolean' || typeof row.created_at !== 'string'
    || !Number.isFinite(Date.parse(row.created_at)) || typeof row.last_login_at !== 'string'
    || !Number.isFinite(Date.parse(row.last_login_at))) throw new Error('Dữ liệu tài khoản không hợp lệ.');
  return { user_id: row.user_id, display_name: row.display_name, provider: row.provider!, role: row.role!,
    chat_blocked: row.chat_blocked, created_at: row.created_at, last_login_at: row.last_login_at };
}

async function request(path: string, init?: RequestInit): Promise<unknown> {
  const response = await fetch(`/api/admin/accounts${path}`, { ...init, credentials: 'same-origin',
    cache: 'no-store', signal: AbortSignal.timeout(10000) });
  if (response.status === 401 || response.status === 403) {
    throw new AdminAccessError('Phiên hoặc quyền quản trị đã thay đổi. Vui lòng kiểm tra lại tài khoản.');
  }
  if (response.status === 404) throw new Error('Tài khoản này không còn tồn tại.');
  if (response.status === 409) throw new Error('Không thể khóa chat của quản trị viên.');
  if (!response.ok) throw new Error('Chưa kết nối được dịch vụ quản trị. Vui lòng thử lại.');
  try { return await response.json(); }
  catch { throw new Error('Dữ liệu tài khoản không hợp lệ.'); }
}

export async function getAccounts(page: number): Promise<AccountsPage> {
  const data = await request(`?page=${page}`) as AccountsPage;
  if (!data || !Array.isArray(data.items) || data.items.length > 20 || !Number.isSafeInteger(data.total)
    || data.total < 0 || data.total < data.items.length || data.page !== page || data.page_size !== 20) {
    throw new Error('Danh sách tài khoản không hợp lệ.');
  }
  return { items: data.items.map(account), total: data.total, page, page_size: 20 };
}

export async function setChatAccess(id: string, blocked: boolean, csrf: string): Promise<ManagedAccount> {
  if (!/^[1-9][0-9]*$/.test(id)) throw new Error('Mã tài khoản không hợp lệ.');
  return account(await request(`/${id}/chat-access`, { method: 'PUT',
    headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf }, body: JSON.stringify({ chat_blocked: blocked }) }));
}
