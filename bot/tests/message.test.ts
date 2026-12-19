import assert from "node:assert/strict";
import test from "node:test";
import { ChannelType, type Message } from "discord.js";
import { loadConfig } from "../src/config.js";
import { handleMessage } from "../src/interactions/message.js";

const config = {
  ...loadConfig({
    DISCORD_TOKEN: "test",
    DISCORD_CLIENT_ID: "111",
    DISCORD_GUILD_ID: "222",
    DISCORD_BOT_API_KEY: "a".repeat(32),
    ADMIN_DISCORD_IDS: "444",
  }),
  chatChannelId: "333",
  ensureMessageGateway: async () => {},
};
const direct = { bot_enabled: true, ask_enabled: false, chat_channel_id: "333" };

function fakeMessage(overrides: Record<string, unknown> = {}) {
  const replies: Array<{ content?: string; allowedMentions: unknown }> = [];
  let typing = 0;
  const send = async (options: (typeof replies)[number]) => { replies.push(options); };
  const message = {
    guildId: config.guildId,
    channelId: config.chatChannelId,
    author: { id: "444", bot: false },
    content: "Cách farm soul trong DS3?",
    client: { user: {} },
    channel: {
      type: ChannelType.GuildText,
      permissionsFor: () => ({ has: () => true }),
      sendTyping: async () => { typing++; },
      send,
    },
    reply: send,
    ...overrides,
  } as unknown as Message;
  return { message, replies, typingCount: () => typing };
}

test("ordinary messages are ignored outside the configured channel and for bots or unauthorized users", async () => {
  for (const overrides of [
    { channelId: "999" },
    { guildId: "999" },
    { author: { id: "444", bot: true } },
    { author: { id: "999", bot: false } },
    { webhookId: "999" },
    { system: true },
    { content: "  " },
  ]) {
    const { message, replies } = fakeMessage(overrides);
    await handleMessage(message, config, async () => assert.fail("unexpected backend request"));
    assert.deepEqual(replies, []);
  }
});

test("switching off the bot disables ordinary chat before the question request", async () => {
  const { message, replies, typingCount } = fakeMessage();
  let requests = 0;
  await handleMessage(message, config, async (input) => {
    requests++;
    assert.match(String(input), /\/api\/chat\/discord\/control\?/);
    return Response.json({ ...direct, bot_enabled: false });
  });
  assert.equal(requests, 1);
  assert.equal(typingCount(), 0);
  assert.deepEqual(replies, []);
});

test("allowed messages use the same authenticated answer API and show checked sources", async () => {
  const { message, replies, typingCount } = fakeMessage();
  let requests = 0;
  await handleMessage(message, config, async (input, init) => {
    requests++;
    assert.equal(new Headers(init?.headers).get("Authorization"), "Bearer " + config.apiKey);
    if (requests === 1) return Response.json(direct);
    assert.equal(String(input), "http://backend:18000/api/chat/discord");
    assert.deepEqual(JSON.parse(String(init?.body)), {
      guild_id: "222", discord_user_id: "444", query: message.content, chat_channel_id: "333",
    });
    return Response.json({
      answer: "Grand Archives [1]", stats: [], warnings: [], images: [],
      sources: [{ id: 1, entity_name: "Grand Archives", source_url: "https://example.com/source" }],
      discord_remaining: 9,
    });
  });
  assert.equal(requests, 2);
  assert.equal(typingCount(), 1);
  assert.equal(replies.length, 1);
  assert.match(replies[0].content!, /Grand Archives \[1\]/);
  assert.match(replies[0].content!, /https:\/\/example.com\/source/);
  assert.doesNotMatch(replies[0].content!, /Lượt hỏi còn hôm nay/);
  assert.deepEqual(replies[0].allowedMentions, { parse: [], repliedUser: false });
});

test("backend rechecks ask state and access; disabled or denied messages remain silent", async () => {
  for (const status of [403, 423, 429]) {
    const { message, replies } = fakeMessage();
    let requests = 0;
    await handleMessage(message, config, async () => ++requests === 1
      ? Response.json(direct) : new Response("", { status }));
    assert.equal(requests, 2);
    assert.equal(replies.length, status === 429 ? 1 : 0);
    if (status === 429) assert.match(replies[0].content!, /giới hạn tốc độ xử lý/);
  }
});

test("a mode change or a different channel prevents ordinary chat even with a stale local setting", async () => {
  for (const state of [
    { bot_enabled: true, ask_enabled: true, chat_channel_id: null },
    { ...direct, chat_channel_id: "999" },
  ]) {
    const { message, replies, typingCount } = fakeMessage();
    let requests = 0;
    await handleMessage(message, config, async () => {
      requests++;
      return Response.json(state);
    });
    assert.equal(requests, 1);
    assert.equal(typingCount(), 0);
    assert.deepEqual(replies, []);
  }
});
