import { SlashCommandBuilder } from "discord.js";
import type { Command } from "./index.js";

export const pingCommand: Command = {
  data: new SlashCommandBuilder().setName("ping").setDescription("Kiểm tra bot Ashen Wan"),
  async execute(interaction) {
    await interaction.reply({ content: `Ashen Wan đang hoạt động. Gateway: ${interaction.client.ws.ping} ms.`,
      allowedMentions: { parse: [] } });
  },
};
