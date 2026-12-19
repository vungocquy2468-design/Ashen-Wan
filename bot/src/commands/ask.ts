import { SlashCommandBuilder } from "discord.js";
import { ask, BackendError } from "../api/client.js";
import type { ChatResponse } from "../api/types.js";
import { chatErrorMessage, formatAnswer, imageEmbeds } from "../utils/format.js";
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
      await interaction.editReply({ content: chatErrorMessage(status), allowedMentions });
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
