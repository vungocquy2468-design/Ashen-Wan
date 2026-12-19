import { SlashCommandBuilder } from "discord.js";
import { ask, BackendError } from "../api/client.js";
import type { ChatResponse } from "../api/types.js";
import { formatAnswer, imageEmbeds } from "../utils/format.js";
import type { Command } from "./index.js";

const allowedMentions = { parse: [] as [] };

export const askCommand: Command = {
  data: new SlashCommandBuilder()
    .setName("ask")
    .setDescription("Hỏi Ashen Wan về Dark Souls III")
    .addStringOption((option) => option.setName("question")
      .setDescription("Nhập câu hỏi của bạn").setRequired(true).setMaxLength(4000)),
  async execute(interaction, config) {
    await interaction.deferReply();
    let response: ChatResponse;
    try {
      response = await ask(config, config.guildId, interaction.user.id,
        interaction.options.getString("question", true));
    } catch (error) {
      const status = error instanceof BackendError ? error.status : 0;
      const message = status === 423 ? "Lệnh /ask đang tắt. Vui lòng chờ quản trị viên bật lại."
        : status === 403 ? "Bạn chưa có quyền sử dụng /ask trong giai đoạn thử nghiệm."
        : status === 429 ? "Bạn đã chạm hạn mức hỏi. Hãy thử lại sau."
          : "Ashen Wan chưa thể trả lời lúc này. Hãy thử lại sau.";
      await interaction.editReply({ content: message, allowedMentions });
      return;
    }
    const parts = formatAnswer(response);
    const embeds = imageEmbeds(response, config.publicUrl);
    await interaction.editReply({ content: parts[0], allowedMentions });
    for (const part of parts.slice(1)) {
      await interaction.followUp({ content: part, allowedMentions });
    }
    if (embeds.length) await interaction.followUp({ embeds, allowedMentions });
  },
};
