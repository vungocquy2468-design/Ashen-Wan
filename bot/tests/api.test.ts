import assert from "node:assert/strict";
import test from "node:test";
import { ask, BackendError, controlAsk, getAskState } from "../src/api/client.js";
import type { ChatResponse } from "../src/api/types.js";
import { loadConfig } from "../src/config.js";
import { formatAnswer, imageEmbeds, messageParts } from "../src/utils/format.js";

const config = loadConfig({
  DISCORD_TOKEN: "test",
  DISCORD_CLIENT_ID: "111111111111111111",
  DISCORD_GUILD_ID: "222222222222222222",
  DISCORD_BOT_API_KEY: "a".repeat(32),
});
const answer: ChatResponse = {
  answer: "Fire Keeper [1]",
  sources: [{ id: 1, entity_name: "Fire Keeper", source_url: "https://example.com/fire-keeper" }],
  warnings: ["Cần kiểm tra số liệu"],
  stats: [{ entity: "Claymore", level: "+10", infusion: "Heavy", attributes: { Physical: "255" } }],
  images: [{ entity_name: "Fire Keeper", caption: "Fire Keeper", media_url: "/api/media/" + "a".repeat(64) }],
  discord_remaining: 9,
};

test("calls the authenticated backend once using the Discord identity", async () => {
  let calls = 0;
  const fake: typeof fetch = async (input, init) => {
    calls++;
    assert.equal(String(input), "http://backend:18000/api/chat/discord");
    assert.equal(new Headers(init?.headers).get("Authorization"), "Bearer " + config.apiKey);
    assert.deepEqual(JSON.parse(String(init?.body)), {
      query: "Fire Keeper", guild_id: config.guildId, discord_user_id: "333",
    });
    return Response.json(answer);
  };
  assert.deepEqual(await ask(config, config.guildId, "333", "Fire Keeper", fake), answer);
  assert.equal(calls, 1);
});

test("a rejected backend request is not retried", async () => {
  let calls = 0;
  await assert.rejects(ask(config, config.guildId, "333", "Fire Keeper", async () => {
    calls++;
    return new Response("", { status: 429 });
  }), (error) => error instanceof BackendError && error.status === 429);
  assert.equal(calls, 1);
});

test("ask control changes state through the authenticated control endpoint", async () => {
  const fake: typeof fetch = async (input, init) => {
    assert.equal(String(input), "http://backend:18000/api/chat/discord/control");
    assert.equal(new Headers(init?.headers).get("Authorization"), "Bearer " + config.apiKey);
    assert.deepEqual(JSON.parse(String(init?.body)), {
      guild_id: config.guildId, discord_user_id: "333", target: "ask", action: "off", channel_id: "456",
    });
    return Response.json({ bot_enabled: true, ask_enabled: false, chat_channel_id: "456" });
  };
  assert.deepEqual(await controlAsk(config, "333", { target: "ask", action: "off", channel_id: "456" }, fake),
    { bot_enabled: true, ask_enabled: false, chat_channel_id: "456" });
});

test("command registration reads persisted state with the bot key", async () => {
  const fake: typeof fetch = async (input, init) => {
    assert.equal(String(input), "http://backend:18000/api/chat/discord/control?guild_id=" + config.guildId);
    assert.equal(init?.method ?? "GET", "GET");
    assert.equal(new Headers(init?.headers).get("Authorization"), "Bearer " + config.apiKey);
    return Response.json({ bot_enabled: true, ask_enabled: false, chat_channel_id: "456" });
  };
  assert.deepEqual(await getAskState(config, fake), { bot_enabled: true, ask_enabled: false, chat_channel_id: "456" });
});

test("formats answer sources stats warnings and approved image URLs", () => {
  const text = formatAnswer(answer).join("\n");
  assert.match(text, /Physical: 255/);
  assert.match(text, /https:\/\/example.com\/fire-keeper/);
  assert.match(text, /Cần kiểm tra số liệu/);
  assert.doesNotMatch(text, /Lượt hỏi còn hôm nay/);
  assert.equal(imageEmbeds(answer, config.publicUrl)[0].toJSON().image?.url,
    "https://ashenwan.io.vn/api/media/" + "a".repeat(64));
});

test("long answers split below Discord limit, including supplementary Unicode", () => {
  const text = "⚔️🔥".repeat(2000);
  const parts = messageParts(text);
  assert(parts.length > 1);
  assert(parts.every((part) => part.length <= 1900));
  assert.equal(parts.join(""), text);
});
