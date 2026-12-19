import {
  ApplicationFlags, ChannelType, MessageFlags, PermissionFlagsBits, SlashCommandBuilder,
  type ChatInputCommandInteraction,
} from "discord.js";
import { BackendError, controlAsk, type BotState, type Control } from "../api/client.js";
import type { BotRuntime } from "../config.js";
import type { Command } from "./index.js";
import { syncAskCommand } from "./registration.js";

// Serialize both controls so a slow Discord registration cannot undo a newer setting.
let pendingControl: Promise<void> = Promise.resolve();

async function changeMode(interaction: ChatInputCommandInteraction, config: BotRuntime, control: Control) {
  if (control.target === "ask" && control.action === "off") {
    if (!config.adminIds.has(interaction.user.id)) return "Chỉ quản trị viên có quyền đổi cách hỏi.";
    if (interaction.channel?.type !== ChannelType.GuildText) return "Hãy chạy lệnh trong kênh văn bản dành cho hỏi đáp.";
    if (!interaction.appPermissions?.has([PermissionFlagsBits.ViewChannel, PermissionFlagsBits.SendMessages])) {
      return "Bot cần quyền xem kênh và gửi tin nhắn tại đây.";
    }
    const app = await interaction.client.application.fetch();
    if (!app.flags.any(ApplicationFlags.GatewayMessageContent | ApplicationFlags.GatewayMessageContentLimited)) {
      return "Hãy bật Message Content Intent trong Developer Portal → Bot, lưu rồi chạy lại /ask-control off. Chế độ hỏi vẫn như cũ.";
    }
    try {
      await config.ensureMessageGateway();
    } catch {
      return "Chưa kết nối được để nhận tin nhắn. Hãy thử lại /ask-control off.";
    }
    control.channel_id = interaction.channelId;
  }

  let state: BotState;
  try {
    state = await controlAsk(config, interaction.user.id, control);
  } catch (error) {
    return error instanceof BackendError && error.status === 403
      ? "Chỉ quản trị viên có quyền điều khiển bot."
      : "Chưa thể cập nhật trạng thái. Dùng /bot-control status để kiểm tra lại.";
  }
  config.chatChannelId = state.chat_channel_id;
  const mode = state.chat_channel_id ? `Nhắn trực tiếp trong <#${state.chat_channel_id}>.` : "Dùng /ask question.";
  const status = state.bot_enabled ? `✅ Đang bật hỏi đáp. ${mode}` : `🔒 Đang tắt hỏi đáp. Đã lưu chế độ “${mode}”`;
  try {
    await syncAskCommand(config, state.ask_enabled, interaction.client.rest);
  } catch {
    console.error("Discord /ask registration sync failed");
    return `${status}\nDiscord chưa đồng bộ danh sách lệnh. Dùng /bot-control status để thử lại.`;
  }
  return status;
}

function createControl(target: Control["target"]): Command {
  const master = target === "bot";
  return {
    data: new SlashCommandBuilder()
      .setName(`${target}-control`)
      .setDescription(master ? "Bật hoặc tắt toàn bộ hỏi đáp" : "Chọn dùng /ask hoặc nhắn trực tiếp trong kênh này")
      .addStringOption((option) => option.setName("action")
        .setDescription("Chọn hành động").setRequired(true)
        .addChoices(
          { name: master ? "Bật hỏi đáp" : "Bật /ask — chỉ hỏi bằng lệnh", value: "on" },
          { name: master ? "Tắt hỏi đáp" : "Tắt /ask — nhắn trực tiếp tại đây", value: "off" },
          { name: "Trạng thái", value: "status" },
        )),
    async execute(interaction, config) {
      await interaction.deferReply({ flags: MessageFlags.Ephemeral });
      const action = interaction.options.getString("action", true);
      if (action !== "on" && action !== "off" && action !== "status") {
        await interaction.editReply("Hành động không hợp lệ.");
        return;
      }
      const result = pendingControl.then(() => changeMode(interaction, config, { target, action }));
      pendingControl = result.then(() => {}, () => {});
      await interaction.editReply(await result);
    },
  };
}

export const askControlCommand = createControl("ask");
export const botControlCommand = createControl("bot");
