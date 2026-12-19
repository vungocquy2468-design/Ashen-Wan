import assert from "node:assert/strict";
import test from "node:test";
import { loadConfig } from "../src/config.js";

const env = {
  DISCORD_TOKEN: "test-token",
  DISCORD_CLIENT_ID: "111111111111111111",
  DISCORD_GUILD_ID: "222222222222222222",
  DISCORD_BOT_API_KEY: "a".repeat(32),
};

test("loads bot config without relying on web login", () => {
  const config = loadConfig(env);
  assert.equal(config.guildId, env.DISCORD_GUILD_ID);
  assert.equal(config.backendUrl.origin, "http://backend:18000");
  assert.equal(config.adminOnly, true);
});

test("rejects missing, invalid or weak bot configuration", () => {
  assert.throws(() => loadConfig({ ...env, DISCORD_TOKEN: "" }));
  assert.throws(() => loadConfig({ ...env, DISCORD_GUILD_ID: "server" }));
  assert.throws(() => loadConfig({ ...env, DISCORD_BOT_API_KEY: "weak" }));
  assert.throws(() => loadConfig({ ...env, BACKEND_URL: "https://secret@example.com" }));
});
