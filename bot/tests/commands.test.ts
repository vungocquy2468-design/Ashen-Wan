import assert from "node:assert/strict";
import test from "node:test";
import { commands } from "../src/commands/index.js";
import { loadConfig } from "../src/config.js";
import { syncAskCommand } from "../src/commands/registration.js";
import { ApplicationCommandType, ChannelType, Routes, type ChatInputCommandInteraction, type REST } from "discord.js";
import type { BotRuntime } from "../src/config.js";

test("guild commands include ask control alongside the existing commands", () => {
  assert.deepEqual([...commands.keys()].sort(), ["about", "ask", "ask-control", "bot-control", "help", "ping"]);
  assert.deepEqual(commands.get("ask")?.data.name, "ask");
  assert.match(JSON.stringify(commands.get("ask")?.data.toJSON()), /"name":"question"/);
  assert.match(JSON.stringify(commands.get("ask-control")?.data.toJSON()), /"value":"off"/);
});

test("visibility sync deletes only the guild slash command /ask and restores it", async () => {
  const config = loadConfig({
    DISCORD_TOKEN: "test",
    DISCORD_CLIENT_ID: "111",
    DISCORD_GUILD_ID: "222",
    DISCORD_BOT_API_KEY: "a".repeat(32),
  });
  const route = Routes.applicationGuildCommands(config.applicationId, config.guildId);
  const registered = [
    { id: "333", type: ApplicationCommandType.ChatInput, name: "ask" },
    { id: "444", type: ApplicationCommandType.ChatInput, name: "ask-control" },
    { id: "555", type: ApplicationCommandType.User, name: "ask" },
  ];
  const deleted: string[] = [];
  const rest: Pick<REST, "get" | "post" | "delete"> = {
    async get(path) {
      assert.equal(path, route);
      return registered;
    },
    async delete(path) {
      assert.equal(path, Routes.applicationGuildCommand(config.applicationId, config.guildId, "333"));
      deleted.push(path);
      registered.shift();
    },
    async post(path, options) {
      assert.equal(path, route);
      assert.deepEqual(options?.body, commands.get("ask")?.data.toJSON());
      registered.unshift({ id: "333", type: ApplicationCommandType.ChatInput, name: "ask" });
    },
  };
  await syncAskCommand(config, false, rest);
  await syncAskCommand(config, false, rest);
  assert.equal(deleted.length, 1);
  assert.deepEqual(registered.map((command) => command.id), ["444", "555"]);
  await syncAskCommand(config, true, rest);
  assert.deepEqual(registered.map((command) => command.id), ["333", "444", "555"]);
});

test("direct mode reports a missing intent without changing the working slash mode", async () => {
  const config: BotRuntime = {
    ...loadConfig({
      DISCORD_TOKEN: "test", DISCORD_CLIENT_ID: "111", DISCORD_GUILD_ID: "222",
      DISCORD_BOT_API_KEY: "a".repeat(32), ADMIN_DISCORD_IDS: "444",
    }),
    chatChannelId: null,
    ensureMessageGateway: async () => assert.fail("unexpected connection"),
  };
  let reply = "";
  const interaction = {
    options: { getString: () => "off" },
    user: { id: "444" },
    channel: { type: ChannelType.GuildText },
    appPermissions: { has: () => true },
    client: { application: { fetch: async () => ({ flags: { any: () => false } }) } },
    deferReply: async () => {},
    editReply: async (content: string) => { reply = content; },
  } as unknown as ChatInputCommandInteraction;
  await commands.get("ask-control")!.execute(interaction, config);
  assert.match(reply, /Message Content Intent/);
  assert.equal(config.chatChannelId, null);
});

test("ask off selects this channel and bot off/on preserves it until ask on", async (t) => {
  let connected = false;
  const config: BotRuntime = {
    ...loadConfig({
      DISCORD_TOKEN: "test", DISCORD_CLIENT_ID: "111", DISCORD_GUILD_ID: "222",
      DISCORD_BOT_API_KEY: "a".repeat(32), ADMIN_DISCORD_IDS: "444",
    }),
    chatChannelId: null,
    ensureMessageGateway: async () => { connected = true; },
  };
  let enabled = true;
  let channel: string | null = null;
  let visible = true;
  const rest = {
    get: async () => visible ? [{ type: ApplicationCommandType.ChatInput, name: "ask", id: "555" }] : [],
    post: async () => { visible = true; },
    delete: async () => { visible = false; },
  };
  t.mock.method(globalThis, "fetch", async (_url: URL, init: RequestInit) => {
    const body = JSON.parse(String(init.body));
    if (body.target === "bot") enabled = body.action === "on";
    if (body.target === "ask") channel = body.channel_id ?? null;
    return Response.json({ bot_enabled: enabled, chat_channel_id: channel, ask_enabled: enabled && !channel });
  });
  async function run(name: string, action: string) {
    const interaction = {
      options: { getString: () => action },
      user: { id: "444" },
      channel: { type: ChannelType.GuildText },
      channelId: "333",
      appPermissions: { has: () => true },
      client: { rest, application: { fetch: async () => ({ flags: { any: () => true } }) } },
      deferReply: async () => {},
      editReply: async () => {},
    } as unknown as ChatInputCommandInteraction;
    await commands.get(name)!.execute(interaction, config);
  }
  await run("ask-control", "off");
  assert(connected && enabled && !visible);
  assert.equal(config.chatChannelId, "333");
  await run("bot-control", "off");
  assert(!enabled && !visible);
  await run("bot-control", "on");
  assert(enabled && !visible);
  assert.equal(config.chatChannelId, "333");
  await run("ask-control", "on");
  assert(enabled && visible);
  assert.equal(config.chatChannelId, null);
});
