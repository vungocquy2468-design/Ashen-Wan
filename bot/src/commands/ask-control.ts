import { MessageFlags, SlashCommandBuilder } from "discord.js";
import { BackendError, controlAsk } from "../api/client.js";
import type { Command } from "./index.js";

export const askControlCommand: Command = {
  data: new SlashCommandBuilder()
    .setName("ask-control")
    .setDescription("Quản trị viên bật, tắt hoặc xem trạng thái /ask")
    .addStringOption((option) => option.setName("action")
      .setDescription("Chọn hành động").setRequired(true)
      .addChoices(
        { name: "Bật", value: "on" },
        { name: "Tắt", value: "off" },
        { name: "Trạng thái", value: "status" },
      )),
  async execute(interaction, config) {
    await interaction.deferReply({ flags: MessageFlags.Ephemeral });
    const action = interaction.options.getString("action", true);
    if (action !== "on" && action !== "off" && action !== "status") {
      await interaction.editReply("Hành động không hợp lệ.");
      return;
    }
    try {
      const enabled = await controlAsk(config, interaction.user.id, action);
      await interaction.editReply(enabled ? "✅ Lệnh /ask đang bật." : "🔒 Lệnh /ask đang tắt.");
    } catch (error) {
      const denied = error instanceof BackendError && error.status === 403;
      await interaction.editReply(denied ? "Chỉ quản trị viên có quyền điều khiển /ask."
        : "Không thể cập nhật trạng thái /ask lúc này.");
    }
  },
};
