import assert from 'node:assert/strict';
import { afterEach, test } from 'node:test';
import { askQuestion, chatHistory } from '../src/api/chat.ts';
import { safeSourceUrl } from '../src/api/client.ts';

const originalFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = originalFetch; });

const answer = {
  answer: 'Estus Shard tăng số lần dùng bình Estus. [1]',
  sources: [{ id: 1, chunk_id: 'chunk-1', entity_id: 'entity-1', table_name: 'items',
    entity_name: 'Estus Shard', source_url: 'https://darksouls3.wikidot.com/tool:estus-shard', text: 'Evidence' }],
  insufficient_evidence: false, needs_clarification: false,
  clarification_options: [], warnings: [], mode: 'hybrid', stats: [],
};

test('gửi đúng câu hỏi, không gửi lịch sử giả hoặc key', async () => {
  globalThis.fetch = async (input, init) => {
    assert.equal(input, '/api/chat');
    assert.equal(init?.method, 'POST');
    assert.deepEqual(JSON.parse(String(init?.body)), { query: 'Estus Shard dùng làm gì?' });
    return Response.json(answer);
  };
  assert.deepEqual(await askQuestion('Estus Shard dùng làm gì?'), answer);
});

test('gửi kèm tối đa 2 lượt trước đã có trả lời', async () => {
  const turn = (id: string, response?: typeof answer) => ({ id, question: `Q${id}`, response, pending: false });
  const turns = [turn('1', answer), turn('2', answer), turn('3'), turn('4', answer), turn('5', answer)];
  assert.deepEqual(chatHistory(turns).map((item) => item.question), ['Q4', 'Q5']);
  assert.deepEqual(chatHistory(turns, '4').map((item) => item.question), ['Q1', 'Q2']);
  assert.deepEqual(chatHistory([]), []);
  const bodies: unknown[] = [];
  globalThis.fetch = async (_input, init) => { bodies.push(JSON.parse(String(init?.body))); return Response.json(answer); };
  await askQuestion('Nó nặng bao nhiêu?', { history: chatHistory(turns) });
  await askQuestion('Estus Shard?');
  assert.deepEqual(bodies[0], { query: 'Nó nặng bao nhiêu?', history: chatHistory(turns) });
  assert.deepEqual(bodies[1], { query: 'Estus Shard?' });
});

test('giữ riêng yêu cầu hỏi lại và thiếu bằng chứng', async () => {
  const clarification = { ...answer, sources: [], answer: 'Bạn muốn hỏi cấp nâng cấp nào?',
    needs_clarification: true, insufficient_evidence: true };
  globalThis.fetch = async () => Response.json(clarification);
  assert.equal((await askQuestion('Heavy bao nhiêu damage?')).needs_clarification, true);
});

test('lỗi quota có thông báo dễ hiểu, không tự gửi lại', async () => {
  let calls = 0;
  globalThis.fetch = async () => { calls++; return Response.json({ detail: 'private detail' }, { status: 429 }); };
  await assert.rejects(askQuestion('test'), /hạn mức/);
  assert.equal(calls, 1);
});

test('response sai cấu trúc hoặc HTML không làm hỏng màn chat', async () => {
  globalThis.fetch = async () => Response.json({ answer: 'Không có sources' });
  await assert.rejects(askQuestion('test'), /không hợp lệ/);
  globalThis.fetch = async () => new Response('<html>proxy error</html>');
  await assert.rejects(askQuestion('test'), /không hợp lệ/);
});

test('request truyền tín hiệu hủy và không nuốt lỗi hủy', async () => {
  const controller = new AbortController();
  controller.abort();
  globalThis.fetch = async (_input, init) => {
    assert.equal(init?.signal?.aborted, true);
    throw new DOMException('cancelled', 'AbortError');
  };
  await assert.rejects(askQuestion('test', { signal: controller.signal }), { name: 'AbortError' });
});

test('chỉ mở nguồn HTTP/HTTPS, chặn URL chạy script', () => {
  assert.equal(safeSourceUrl('https://darksouls3.wikidot.com'), 'https://darksouls3.wikidot.com/');
  for (const value of ['javascript:alert(1)', 'data:text/html,bad', '/relative', 'invalid']) {
    assert.equal(safeSourceUrl(value), undefined);
  }
});

test('nhận bảng chỉ số và mode agentic; stats sai kiểu thì báo lỗi', async () => {
  const stats = [{ entity: 'Claymore', table: 'weapons_upgrades', level: '+10', infusion: 'Heavy',
    attributes: { Physical: '255', 'STR scaling': 'A' }, source_url: 'https://darksouls3.wikidot.com/weapon:claymore' }];
  globalThis.fetch = async () => Response.json({ ...answer, mode: 'agentic', stats });
  const result = await askQuestion('Claymore Heavy +10 và Lothric Knight Sword Heavy +10?');
  assert.equal(result.mode, 'agentic');
  assert.deepEqual(result.stats, stats);
  globalThis.fetch = async () => Response.json({ ...answer, stats: [{ ...stats[0], attributes: { Physical: 255 } }] });
  await assert.rejects(askQuestion('Claymore?'), /không hợp lệ/);
});

test('backend cũ không có stats vẫn dùng được', async () => {
  const { stats: _, ...oldAnswer } = answer;
  globalThis.fetch = async () => Response.json(oldAnswer);
  assert.deepEqual((await askQuestion('Estus Shard?')).stats, []);
});

test('giữ riêng toàn văn gốc và bản dịch tiếng Việt; từ chối bản dịch sai kiểu', async () => {
  const translated = { ...answer, sources: [{ ...answer.sources[0], text_vi: 'Mảnh Estus tăng số lần dùng bình Estus.' }] };
  globalThis.fetch = async () => Response.json(translated);
  assert.deepEqual(await askQuestion('Estus Shard?'), translated);
  for (const text_vi of [null, 42, {}]) {
    globalThis.fetch = async () => Response.json({ ...answer, sources: [{ ...answer.sources[0], text_vi }] });
    await assert.rejects(askQuestion('Estus Shard?'), /không hợp lệ/);
  }
});
