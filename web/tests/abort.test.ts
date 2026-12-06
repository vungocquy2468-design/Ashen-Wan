import assert from 'node:assert/strict';
import { test } from 'node:test';
import { timeoutSignal } from '../src/api/abort.ts';

test('timeoutSignal hủy theo tín hiệu ngoài, giữ lý do', () => {
  const outer = new AbortController();
  const { signal, clear } = timeoutSignal(60_000, outer.signal);
  assert.equal(signal.aborted, false);
  outer.abort('stop');
  assert.equal(signal.aborted, true);
  assert.equal(signal.reason, 'stop');
  clear();
});

test('timeoutSignal hủy ngay nếu tín hiệu ngoài đã hủy', () => {
  const outer = new AbortController();
  outer.abort('stop');
  const { signal, clear } = timeoutSignal(60_000, outer.signal);
  assert.equal(signal.aborted, true);
  clear();
});

test('timeoutSignal hết giờ thì báo TimeoutError', async () => {
  const { signal, clear } = timeoutSignal(5);
  await new Promise((resolve) => setTimeout(resolve, 30));
  assert.equal(signal.aborted, true);
  assert.equal((signal.reason as DOMException).name, 'TimeoutError');
  clear();
});

test('không còn dùng AbortSignal.any (Safari iOS cũ không có)', () => {
  const realAny = AbortSignal.any;
  // @ts-expect-error mô phỏng trình duyệt cũ
  delete AbortSignal.any;
  try { assert.doesNotThrow(() => timeoutSignal(10, new AbortController().signal).clear()); }
  finally { AbortSignal.any = realAny; }
});
