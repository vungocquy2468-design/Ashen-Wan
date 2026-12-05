import assert from 'node:assert/strict';
import { afterEach, test } from 'node:test';
import { askQuestion, chatHistory } from '../src/api/chat.ts';
import { ChatAccessError, safeSourceUrl } from '../src/api/client.ts';

const originalFetch = globalThis.fetch;

test('chat 401/403 báo thay đổi quyền, gửi cookie và không tự retry', async () => {
  for (const status of [401, 403]) {
    let calls = 0;
    globalThis.fetch = async (_url, init) => {
      calls++;
      assert.equal(init?.credentials, 'same-origin');
      assert.equal(init?.cache, 'no-store');
      return new Response('private server detail', { status });
    };
    await assert.rejects(askQuestion('Fire Keeper'), error => error instanceof ChatAccessError && !error.message.includes('private'));
    assert.equal(calls, 1);
  }
});
afterEach(() => { globalThis.fetch = originalFetch; });

const answer = {
  answer: 'Estus Shard tăng số lần dùng bình Estus. [1]',
  sources: [{ id: 1, chunk_id: 'chunk-1', entity_id: 'entity-1', table_name: 'items',
    entity_name: 'Estus Shard', source_url: 'https://darksouls3.wikidot.com/tool:estus-shard', text: 'Evidence' }],
  insufficient_evidence: false, needs_clarification: false,
  clarification_options: [], warnings: [], mode: 'hybrid', stats: [], images: [],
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

const imageId = 'a'.repeat(64);
const image = { image_id: imageId, entity_name: 'Estus Shard', media_url: `/api/media/${imageId}`,
  caption: 'Ảnh nhận diện Estus Shard', kind: 'entity', source_ids: [1],
  source_page_url: 'https://darksouls3.wikidot.com/tool:estus-shard',
  credit: 'Dark Souls III Wikidot; FromSoftware / Bandai Namco.', width: 512, height: 512 };

test('response cũ thiếu images được chuẩn hóa thành danh sách rỗng', async () => {
  const { images: _images, ...legacy } = answer;
  globalThis.fetch = async () => Response.json(legacy);
  assert.deepEqual((await askQuestion('Estus Shard?')).images, []);
});

test('giữ metadata ảnh hợp lệ và nguồn theo thứ tự response', async () => {
  globalThis.fetch = async () => Response.json({ ...answer, images: [image] });
  assert.deepEqual((await askQuestion('Estus Shard?')).images, [image]);
  const grouped = { ...image, source_ids: [1, 2] };
  globalThis.fetch = async () => Response.json({ ...answer,
    sources: [...answer.sources, { ...answer.sources[0], id: 2 }], images: [grouped] });
  assert.deepEqual((await askQuestion('Estus Shard?')).images, [grouped]);
});

test('từ chối ảnh sai hợp đồng, URL ngoài media và nguồn không có bằng chứng', async () => {
  const patches = [
    { media_url: 'https://example.com/image.jpg' }, { media_url: `/api/media/${'b'.repeat(64)}` },
    { image_id: '../file' }, { source_page_url: 'javascript:alert(1)' },
    { source_page_url: 'https://darksouls3.wikidot.com.evil.test/image' },
    { source_ids: [] }, { source_ids: [2] }, { source_ids: [1, 1] },
    { caption: '' }, { credit: ' ' }, { entity_name: 1 }, { kind: 'location' },
    { width: 0 }, { height: 1.5 }, { width: 8193 }, { width: 8192, height: 8192 },
  ];
  const invalid = [null, {}, [image, image], Array.from({ length: 11 }, () => image),
    ...patches.map((patch) => [{ ...image, ...patch }])];
  for (const images of invalid) {
    globalThis.fetch = async () => Response.json({ ...answer, images });
    await assert.rejects(askQuestion('Estus Shard?'), /không hợp lệ/, JSON.stringify(images));
  }
  for (const status of ['insufficient_evidence', 'needs_clarification', 'unverified']) {
    globalThis.fetch = async () => Response.json({ ...answer, images: [image], [status]: true });
    await assert.rejects(askQuestion('Estus Shard?'), /không hợp lệ/);
  }
  globalThis.fetch = async () => Response.json({ ...answer,
    sources: [...answer.sources, { ...answer.sources[0], id: 2 }], images: [{ ...image, source_ids: [2, 1] }] });
  await assert.rejects(askQuestion('Estus Shard?'), /không hợp lệ/);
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

test('429 hạn mức khách báo đúng lý do; 429 khác dùng thông báo chung', async () => {
  const cases: [unknown, RegExp][] = [
    [{ detail: 'guest_rate_limit' }, /hỏi nhanh quá/],
    [{ detail: 'guest_daily_limit' }, /hết lượt hỏi của khách/],
    [{ detail: 'guest_total_limit' }, /lượt hỏi chung của máy chủ/],
    [{ detail: 'Quota exceeded' }, /hạn mức hỏi đáp/],
  ];
  for (const [body, message] of cases) {
    globalThis.fetch = async () => Response.json(body, { status: 429 });
    await assert.rejects(askQuestion('Fire Keeper'), message);
  }
  globalThis.fetch = async () => new Response('not json', { status: 429 });
  await assert.rejects(askQuestion('Fire Keeper'), /hạn mức hỏi đáp/);
});

test('nhận số lượt khách còn lại, từ chối giá trị sai', async () => {
  globalThis.fetch = async () => Response.json({ ...answer, guest_remaining: 7 });
  assert.equal((await askQuestion('Fire Keeper')).guest_remaining, 7);
  globalThis.fetch = async () => Response.json({ ...answer, guest_remaining: null });
  assert.equal((await askQuestion('Fire Keeper')).guest_remaining, null);
  for (const value of [-1, 1.5, '7']) {
    globalThis.fetch = async () => Response.json({ ...answer, guest_remaining: value });
    await assert.rejects(askQuestion('Fire Keeper'), /không hợp lệ/);
  }
});
