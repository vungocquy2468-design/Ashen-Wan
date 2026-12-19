import { MessageFlags, SlashCommandBuilder } from "discord.js";
import { BackendError, controlAsk } from "../api/client.js";
import type { Command } from "./index.js";
import { syncAskCommand } from "./registration.js";

// Keep the database update and the Discord registration in the same order.
let pendingControl: Promise<void> = Promise.resolve();

export const askControlCommand: Command = {
  data: new SlashCommandBuilder()
    .setName("ask-control")
    .setDescription("Quản trị viên hiện, ẩn hoặc xem trạng thái /ask")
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
    const update = pendingControl.then(async () => {
      let enabled: boolean;
      try {
        enabled = await controlAsk(config, interaction.user.id, action);
      } catch (error) {
        const denied = error instanceof BackendError && error.status === 403;
        await interaction.editReply(denied ? "Chỉ quản trị viên có quyền điều khiển /ask."
          : "Không thể cập nhật trạng thái /ask lúc này.");
        return;
      }
      try {
        await syncAskCommand(config, enabled);
      } catch {
        console.error("Discord /ask registration sync failed");
        await interaction.editReply(`Backend đã ${enabled ? "bật" : "tắt"} /ask, nhưng Discord chưa đồng bộ. Hãy dùng /ask-control action:status để thử lại.`);
        return;
      }
      await interaction.editReply(enabled ? "✅ Đã bật và hiện /ask trong danh sách lệnh."
        : "🔒 Đã tắt và ẩn /ask khỏi danh sách lệnh.");
    });
    pendingControl = update.catch(() => {});
    await update;
  },
};
