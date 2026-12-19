import type { ChatInputCommandInteraction } from "discord.js";
import type { BotRuntime } from "../config.js";
import { askCommand } from "./ask.js";
import { pingCommand } from "./ping.js";
import { helpCommand } from "./help.js";
import { aboutCommand } from "./about.js";
import { askControlCommand, botControlCommand } from "./ask-control.js";

export interface Command {
  data: { name: string; toJSON(): object };
  execute(interaction: ChatInputCommandInteraction, config: BotRuntime): Promise<void>;
}

export const commands = new Map([askCommand, pingCommand, helpCommand, aboutCommand, askControlCommand, botControlCommand]
  .map((command): [string, Command] => [command.data.name, command]));
