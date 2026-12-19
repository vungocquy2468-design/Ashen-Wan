import assert from "node:assert/strict";
import test from "node:test";
import { commands } from "../src/commands/index.js";
import { loadConfig } from "../src/config.js";
import { syncAskCommand } from "../src/commands/registration.js";
import { ApplicationCommandType, Routes, type REST } from "discord.js";

test("guild commands include ask control alongside the existing commands", () => {
  assert.deepEqual([...commands.keys()].sort(), ["about", "ask", "ask-control", "help", "ping"]);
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
