import { SlashCommandBuilder } from "discord.js";
import type { Command } from "./index.js";

export const helpCommand: Command = {
  data: new SlashCommandBuilder().setName("help").setDescription("Cách sử dụng Ashen Wan"),
  async execute(interaction) {
    await interaction.reply({
      content: "**Ashen Wan**\n/ask question: hỏi đáp về Dark Souls III\n/ping: kiểm tra bot\n/about: giới thiệu dự án",
      allowedMentions: { parse: [] },
    });
  },
};
