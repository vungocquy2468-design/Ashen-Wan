import { ApplicationCommandType, REST, Routes, type APIApplicationCommand } from "discord.js";
import type { BotConfig } from "../config.js";
import { askCommand } from "./ask.js";

export async function syncAskCommand(
  config: BotConfig,
  enabled: boolean,
  rest: Pick<REST, "get" | "post" | "delete"> = new REST({ version: "10", timeout: 15_000 }).setToken(config.token),
): Promise<void> {
  const route = Routes.applicationGuildCommands(config.applicationId, config.guildId);
  if (enabled) {
    await rest.post(route, { body: askCommand.data.toJSON() });
    return;
  }
  const registered = await rest.get(route) as APIApplicationCommand[];
  const ask = registered.find((command) =>
    command.type === ApplicationCommandType.ChatInput && command.name === askCommand.data.name);
  if (ask) {
    await rest.delete(Routes.applicationGuildCommand(config.applicationId, config.guildId, ask.id));
  }
}
