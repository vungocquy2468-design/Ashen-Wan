import assert from 'node:assert/strict';
import { afterEach, test } from 'node:test';
import { getAuthConfig, getSession, logout } from '../src/api/auth.ts';

const originalFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = originalFetch; });
const session = { user: { user_id: '9007199254740993', display_name: 'Ashen One', avatar_url: null, role: 'user', chat_blocked: false }, csrf_token: 'a'.repeat(64) };

test('đọc phiên bằng cookie cùng origin, không cache và giữ ID dạng chuỗi', async () => {
  globalThis.fetch = async (url, init) => {
    assert.equal(url, '/api/auth/me');
    assert.equal(init?.credentials, 'same-origin');
    assert.equal(init?.cache, 'no-store');
    return Response.json({ ...session, email: 'ignored@example.test', token: 'never-retain' });
  };
  assert.deepEqual(await getSession(), session);
});

test('401 là khách; lỗi máy chủ không bị hiểu thành đăng xuất', async () => {
  globalThis.fetch = async () => new Response(null, { status: 401 });
  assert.equal(await getSession(), null);
  globalThis.fetch = async () => new Response('private server detail', { status: 503 });
  await assert.rejects(getSession(), /Không thể/);
});

test('từ chối role/ID/CSRF sai hợp đồng', async () => {
  for (const value of [null, { ...session, csrf_token: 'bad' }, { ...session, user: { ...session.user, role: 'owner' } },
    { ...session, user: { ...session.user, chat_blocked: 'true' } },
    { ...session, user: { ...session.user, user_id: 1 } }]) {
    globalThis.fetch = async () => Response.json(value);
    await assert.rejects(getSession(), /không hợp lệ/);
  }
});

test('đăng xuất gửi CSRF và chấp nhận 204 không có JSON', async () => {
  globalThis.fetch = async (url, init) => {
    assert.equal(url, '/api/auth/logout');
    assert.equal(init?.method, 'POST');
    assert.equal(new Headers(init?.headers).get('X-CSRF-Token'), session.csrf_token);
    return new Response(null, { status: 204 });
  };
  await logout(session.csrf_token);
});

test('cấu hình nhận riêng cờ Google và Discord, bỏ trường bí mật', async () => {
  globalThis.fetch = async () => Response.json({ google_enabled: true, discord_enabled: false, client_secret: 'ignored' });
  assert.deepEqual(await getAuthConfig(), { google_enabled: true, discord_enabled: false, guest_enabled: false });
  globalThis.fetch = async () => Response.json({ google_enabled: false, discord_enabled: true });
  assert.deepEqual(await getAuthConfig(), { google_enabled: false, discord_enabled: true, guest_enabled: false });
});

test('tương thích server Google cũ; từ chối cấu hình provider sai kiểu', async () => {
  globalThis.fetch = async () => Response.json({ google_enabled: true });
  assert.deepEqual(await getAuthConfig(), { google_enabled: true, discord_enabled: false, guest_enabled: false });
  globalThis.fetch = async () => Response.json({ google_enabled: 'yes' });
  await assert.rejects(getAuthConfig(), /không hợp lệ/);
  globalThis.fetch = async () => Response.json({ google_enabled: true, discord_enabled: 'yes' });
  await assert.rejects(getAuthConfig(), /không hợp lệ/);
  globalThis.fetch = async () => Response.json({ google_enabled: true, discord_enabled: true, guest_enabled: 'yes' });
  await assert.rejects(getAuthConfig(), /không hợp lệ/);
});

test('cờ khách đọc từ server', async () => {
  globalThis.fetch = async () => Response.json({ google_enabled: true, discord_enabled: true, guest_enabled: true });
  assert.deepEqual(await getAuthConfig(), { google_enabled: true, discord_enabled: true, guest_enabled: true });
});
