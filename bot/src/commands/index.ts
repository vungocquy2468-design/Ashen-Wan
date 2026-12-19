import type { ChatInputCommandInteraction } from "discord.js";
import type { BotConfig } from "../config.js";
import { askCommand } from "./ask.js";
import { pingCommand } from "./ping.js";
import { helpCommand } from "./help.js";
import { aboutCommand } from "./about.js";
import { askControlCommand } from "./ask-control.js";

export interface Command {
  data: { name: string; toJSON(): object };
  execute(interaction: ChatInputCommandInteraction, config: BotConfig): Promise<void>;
}

export const commands = new Map([askCommand, pingCommand, helpCommand, aboutCommand, askControlCommand]
  .map((command): [string, Command] => [command.data.name, command]));
