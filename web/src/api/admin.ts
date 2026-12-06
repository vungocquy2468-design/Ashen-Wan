import { timeoutSignal } from './abort.ts';

export interface ManagedAccount {
  user_id: string;
  display_name: string;
  provider: 'google' | 'discord';
  role: 'user' | 'admin';
  chat_blocked: boolean;
  created_at: string;
  last_login_at: string;
  questions_today: number;
  questions_7d: number;
}
export interface AccountsPage { items: ManagedAccount[]; total: number; page: number; page_size: number }
export interface AccountFilters { q?: string; provider?: 'google' | 'discord'; status?: 'blocked' | 'allowed' }
export interface AdminAction {
  action_id: string;
  action: 'block_chat' | 'unblock_chat';
  reason: string | null;
  created_at: string;
  admin_name: string | null;
  target_name: string | null;
}
export interface ActionsPage { items: AdminAction[]; total: number; page: number; page_size: number }

export class AdminAccessError extends Error {}

const count = (value: unknown) => Number.isSafeInteger(value) && (value as number) >= 0;
const isDate = (value: unknown) => typeof value === 'string' && Number.isFinite(Date.parse(value));
const optionalText = (value: unknown) => value === null || (typeof value === 'string' && value.length > 0);

function account(value: unknown): ManagedAccount {
  const row = value as Partial<ManagedAccount> | null;
  if (!row || typeof row.user_id !== 'string' || !/^[1-9][0-9]*$/.test(row.user_id)
    || typeof row.display_name !== 'string' || !row.display_name.trim()
    || !['google', 'discord'].includes(row.provider ?? '') || !['user', 'admin'].includes(row.role ?? '')
    || typeof row.chat_blocked !== 'boolean' || !isDate(row.created_at) || !isDate(row.last_login_at)
    || !count(row.questions_today) || !count(row.questions_7d)) throw new Error('Dữ liệu tài khoản không hợp lệ.');
  return { user_id: row.user_id, display_name: row.display_name, provider: row.provider!, role: row.role!,
    chat_blocked: row.chat_blocked, created_at: row.created_at!, last_login_at: row.last_login_at!,
    questions_today: row.questions_today!, questions_7d: row.questions_7d! };
}

function action(value: unknown): AdminAction {
  const row = value as Partial<AdminAction> | null;
  if (!row || typeof row.action_id !== 'string' || !/^[1-9][0-9]*$/.test(row.action_id)
    || !['block_chat', 'unblock_chat'].includes(row.action ?? '') || !isDate(row.created_at)
    || !optionalText(row.reason) || !optionalText(row.admin_name) || !optionalText(row.target_name)) {
    throw new Error('Dữ liệu lịch sử không hợp lệ.');
  }
  return { action_id: row.action_id, action: row.action!, reason: row.reason ?? null, created_at: row.created_at!,
    admin_name: row.admin_name ?? null, target_name: row.target_name ?? null };
}

async function request(path: string, init?: RequestInit): Promise<unknown> {
  const response = await fetch(`/api/admin${path}`, { ...init, credentials: 'same-origin',
    cache: 'no-store', signal: timeoutSignal(10_000).signal });
  if (response.status === 401 || response.status === 403) {
    throw new AdminAccessError('Phiên hoặc quyền quản trị đã thay đổi. Vui lòng kiểm tra lại tài khoản.');
  }
  if (response.status === 404) throw new Error('Tài khoản này không còn tồn tại.');
  if (response.status === 409) throw new Error('Không thể khóa chat của quản trị viên.');
  if (!response.ok) throw new Error('Chưa kết nối được dịch vụ quản trị. Vui lòng thử lại.');
  try { return await response.json(); }
  catch { throw new Error('Dữ liệu tài khoản không hợp lệ.'); }
}

function page<T>(data: unknown, current: number, parse: (value: unknown) => T, message: string) {
  const body = data as { items?: unknown; total?: unknown; page?: unknown; page_size?: unknown } | null;
  if (!body || !Array.isArray(body.items) || body.items.length > 20 || !count(body.total)
    || (body.total as number) < body.items.length || body.page !== current || body.page_size !== 20) {
    throw new Error(message);
  }
  return { items: body.items.map(parse), total: body.total as number, page: current, page_size: 20 };
}

export async function getAccounts(current: number, filters: AccountFilters = {}): Promise<AccountsPage> {
  const params = new URLSearchParams({ page: String(current) });
  const q = filters.q?.trim();
  if (q) params.set('q', q.slice(0, 100));
  if (filters.provider) params.set('provider', filters.provider);
  if (filters.status) params.set('status', filters.status);
  return page(await request(`/accounts?${params}`), current, account, 'Danh sách tài khoản không hợp lệ.');
}

export async function getActions(current: number): Promise<ActionsPage> {
  return page(await request(`/actions?page=${current}`), current, action, 'Lịch sử thao tác không hợp lệ.');
}

export async function setChatAccess(id: string, blocked: boolean, csrf: string, reason?: string): Promise<ManagedAccount> {
  if (!/^[1-9][0-9]*$/.test(id)) throw new Error('Mã tài khoản không hợp lệ.');
  const note = reason?.trim().slice(0, 200);
  return account(await request(`/accounts/${id}/chat-access`, { method: 'PUT',
    headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf },
    body: JSON.stringify(note ? { chat_blocked: blocked, reason: note } : { chat_blocked: blocked }) }));
}
