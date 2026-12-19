import { SlashCommandBuilder } from "discord.js";
import type { Command } from "./index.js";

export const aboutCommand: Command = {
  data: new SlashCommandBuilder().setName("about").setDescription("Giới thiệu Ashen Wan"),
  async execute(interaction, config) {
    await interaction.reply({ content: `Ashen Wan — hỏi đáp có nguồn về Dark Souls III.\n<${config.publicUrl.href}>`,
      allowedMentions: { parse: [] } });
  },
};
