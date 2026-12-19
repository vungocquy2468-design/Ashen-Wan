import { MessageFlags, type Interaction } from "discord.js";
import { commands } from "../commands/index.js";
import type { BotRuntime } from "../config.js";

export async function handleInteraction(interaction: Interaction, config: BotRuntime): Promise<void> {
  if (!interaction.isChatInputCommand()) return;
  if (interaction.guildId !== config.guildId) {
    await interaction.reply({ content: "Bot chỉ hoạt động trong server đã cấu hình.", flags: MessageFlags.Ephemeral });
    return;
  }
  const command = commands.get(interaction.commandName);
  if (!command) return;
  try {
    await command.execute(interaction, config);
  } catch {
    const message = { content: "Không thể xử lý lệnh lúc này. Hãy thử lại sau.", allowedMentions: { parse: [] as [] } };
    if (interaction.replied) {
      await interaction.followUp({ ...message, flags: MessageFlags.Ephemeral });
    } else if (interaction.deferred) {
      await interaction.editReply(message);
    } else {
      await interaction.reply({ ...message, flags: MessageFlags.Ephemeral });
    }
  }
}
