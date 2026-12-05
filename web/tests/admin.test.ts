import assert from 'node:assert/strict';
import { afterEach, test } from 'node:test';
import { AdminAccessError, getAccounts, setChatAccess } from '../src/api/admin.ts';

const originalFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = originalFetch; });
const account = { user_id: '9007199254740993', display_name: 'Ashen', provider: 'discord', role: 'admin',
  chat_blocked: false, created_at: '2026-12-05T09:00:00Z', last_login_at: '2026-12-05T09:00:00Z' };

test('admin 401/403 yêu cầu kiểm tra lại quyền', async () => {
  for (const status of [401, 403]) {
    globalThis.fetch = async () => new Response(null, { status });
    await assert.rejects(getAccounts(1), AdminAccessError);
    await assert.rejects(setChatAccess('1', true, 'a'.repeat(64)), AdminAccessError);
  }
});

test('admin list keeps string IDs, strips secrets, uses cookie and no cache', async () => {
  globalThis.fetch = async (url, init) => {
    assert.equal(url, '/api/admin/accounts?page=2');
    assert.equal(init?.credentials, 'same-origin');
    assert.equal(init?.cache, 'no-store');
    return Response.json({ items: [{ ...account, token: 'ignored' }], total: 21, page: 2, page_size: 20 });
  };
  assert.deepEqual(await getAccounts(2), { items: [account], total: 21, page: 2, page_size: 20 });
});

test('writes send an explicit boolean and CSRF', async () => {
  globalThis.fetch = async (url, init) => {
    assert.equal(url, `/api/admin/accounts/${account.user_id}/chat-access`);
    assert.equal(init?.method, 'PUT');
    assert.equal(new Headers(init?.headers).get('X-CSRF-Token'), 'a'.repeat(64));
    assert.deepEqual(JSON.parse(String(init?.body)), { chat_blocked: true });
    return Response.json({ ...account, chat_blocked: true });
  };
  assert.equal((await setChatAccess(account.user_id, true, 'a'.repeat(64))).chat_blocked, true);
});

test('reject malformed payloads and do not display raw server details', async () => {
  for (const patch of [{ user_id: 1 }, { role: 'owner' }, { chat_blocked: 'true' }, { created_at: 'bad' }]) {
    globalThis.fetch = async () => Response.json({ items: [{ ...account, ...patch }], total: 1, page: 1, page_size: 20 });
    await assert.rejects(getAccounts(1), /không hợp lệ/);
  }
  globalThis.fetch = async () => new Response('private password', { status: 503 });
  await assert.rejects(getAccounts(1), error => error instanceof Error && !error.message.includes('private'));
});

test('malformed JSON does not expose raw response content', async () => {
  globalThis.fetch = async () => new Response('<private-database-error>');
  await assert.rejects(getAccounts(1), error => error instanceof Error && /không hợp lệ/.test(error.message)
    && !error.message.includes('private'));
});

test('409 explains that admins cannot be blocked without treating it as lost access', async () => {
  globalThis.fetch = async () => new Response(null, { status: 409 });
  await assert.rejects(setChatAccess('1', true, 'a'.repeat(64)),
    error => error instanceof Error && !(error instanceof AdminAccessError) && /quản trị viên/.test(error.message));
});
