import { REST, Routes } from "discord.js";
import { commands } from "./commands/index.js";
import { loadConfig } from "./config.js";
import { getAskState } from "./api/client.js";
import { syncAskCommand } from "./commands/registration.js";

const config = loadConfig();
const rest = new REST({ version: "10" }).setToken(config.token);
try {
  for (const command of commands.values()) {
    if (command.data.name === "ask") continue;
    await rest.post(Routes.applicationGuildCommands(config.applicationId, config.guildId),
      { body: command.data.toJSON() });
    console.info(`Registered /${command.data.name}`);
  }
  const state = await getAskState(config);
  await syncAskCommand(config, state.ask_enabled, rest);
  console.info(state.ask_enabled ? "Registered /ask" : "/ask is hidden");
} catch {
  console.error("Discord command registration failed. Check token, application and server configuration.");
  process.exitCode = 1;
}
