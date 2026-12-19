import { SlashCommandBuilder } from "discord.js";
import { getAskState } from "../api/client.js";
import type { Command } from "./index.js";

export const helpCommand: Command = {
  data: new SlashCommandBuilder().setName("help").setDescription("Cách sử dụng Ashen Wan"),
  async execute(interaction, config) {
    await interaction.deferReply();
    const state = await getAskState(config);
    const chat = !state.bot_enabled ? "Hỏi đáp đang tắt."
      : state.chat_channel_id ? `Gửi câu hỏi trực tiếp trong <#${state.chat_channel_id}>.`
      : "Dùng /ask question để hỏi về Dark Souls III.";
    await interaction.editReply({
      content: `**Ashen Wan**\n${chat}\n/bot-control — bật hoặc tắt hỏi đáp (quản trị viên)\n/ask-control — chọn dùng /ask hoặc chat trực tiếp (quản trị viên)\n/ping — kiểm tra bot\n/about — giới thiệu dự án`,
      allowedMentions: { parse: [] },
    });
  },
};
