import { REST, Routes } from "discord.js";
import { commands } from "./commands/index.js";
import { loadConfig } from "./config.js";

const config = loadConfig();
const rest = new REST({ version: "10" }).setToken(config.token);
try {
  for (const command of commands.values()) {
    await rest.post(Routes.applicationGuildCommands(config.applicationId, config.guildId),
      { body: command.data.toJSON() });
    console.info(`Registered /${command.data.name}`);
  }
} catch {
  console.error("Discord command registration failed. Check token, application and server configuration.");
  process.exitCode = 1;
}
