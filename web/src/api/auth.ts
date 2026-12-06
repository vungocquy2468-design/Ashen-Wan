import { timeoutSignal } from './abort.ts';

export interface Account {
  user_id: string;
  display_name: string;
  avatar_url: string | null;
  role: 'user' | 'admin';
  chat_blocked: boolean;
}
export interface AuthSession { user: Account; csrf_token: string }
export interface AuthConfig { google_enabled: boolean; discord_enabled: boolean; guest_enabled: boolean }

async function request(path: string, init?: RequestInit): Promise<Response> {
  const response = await fetch(`/api/auth/${path}`, { ...init, credentials: 'same-origin', cache: 'no-store',
    signal: timeoutSignal(10_000).signal });
  if (!response.ok && !(path === 'me' && response.status === 401)) {
    throw new Error('Không thể kết nối dịch vụ đăng nhập. Vui lòng thử lại.');
  }
  return response;
}

export async function getAuthConfig(): Promise<AuthConfig> {
  const data = await (await request('config')).json();
  if (typeof data?.google_enabled !== 'boolean'
    || (data.discord_enabled !== undefined && typeof data.discord_enabled !== 'boolean')
    || (data.guest_enabled !== undefined && typeof data.guest_enabled !== 'boolean')) {
    throw new Error('Cấu hình đăng nhập không hợp lệ.');
  }
  // Server cũ chưa có cờ khách: coi như tắt.
  return { google_enabled: data.google_enabled, discord_enabled: data.discord_enabled ?? false,
    guest_enabled: data.guest_enabled ?? false };
}

export async function getSession(): Promise<AuthSession | null> {
  const response = await request('me');
  if (response.status === 401) return null;
  const data = await response.json();
  const user = data?.user;
  if (!user || typeof user.user_id !== 'string' || !/^\d+$/.test(user.user_id)
    || typeof user.display_name !== 'string' || !user.display_name.trim()
    || (user.avatar_url !== null && typeof user.avatar_url !== 'string')
    || !['user', 'admin'].includes(user.role) || typeof user.chat_blocked !== 'boolean' || typeof data.csrf_token !== 'string'
    || !/^[a-f0-9]{64}$/.test(data.csrf_token)) throw new Error('Thông tin phiên đăng nhập không hợp lệ.');
  return { user: { user_id: user.user_id, display_name: user.display_name,
    avatar_url: user.avatar_url, role: user.role, chat_blocked: user.chat_blocked }, csrf_token: data.csrf_token };
}

export async function logout(csrf: string): Promise<void> {
  await request('logout', { method: 'POST', headers: { 'X-CSRF-Token': csrf } });
}
