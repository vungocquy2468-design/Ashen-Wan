import { ChannelType, PermissionFlagsBits, type Message } from "discord.js";
import { ask, BackendError, getAskState } from "../api/client.js";
import type { BotRuntime } from "../config.js";
import type { ChatResponse } from "../api/types.js";
import { chatErrorMessage, formatAnswer, imageEmbeds } from "../utils/format.js";

const allowedMentions = { parse: [] as [], repliedUser: false };

export async function handleMessage(
  message: Message,
  config: BotRuntime,
  request: typeof fetch = fetch,
): Promise<void> {
  if (!config.chatChannelId || message.guildId !== config.guildId ||
      message.channelId !== config.chatChannelId || message.channel.type !== ChannelType.GuildText ||
      message.author.bot || message.webhookId || message.system) return;
  // Skip other members in trial mode; the backend still enforces its own access checks.
  if (config.adminOnly && !config.adminIds.has(message.author.id)) return;
  const query = message.content.trim();
  if (!query) return;

  const channel = message.channel;
  const send = (content: string) => {
    const options = { content, allowedMentions };
    return channel.permissionsFor(message.client.user)?.has(PermissionFlagsBits.ReadMessageHistory)
      ? message.reply(options) : channel.send(options);
  };
  let response: ChatResponse;
  try {
    const state = await getAskState(config, request);
    if (!state.bot_enabled || state.chat_channel_id !== message.channelId) return;
    const typing = () => void channel.sendTyping().catch(() => {});
    typing();
    const timer = setInterval(typing, 8000);
    try {
      response = await ask(config, config.guildId, message.author.id, query, request, message.channelId);
    } finally {
      clearInterval(timer);
    }
  } catch (error) {
    const status = error instanceof BackendError ? error.status : 0;
    if (status === 403 || status === 423) return;
    await send(chatErrorMessage(status));
    return;
  }
  const parts = formatAnswer(response);
  await send(parts[0]);
  for (const part of parts.slice(1)) await channel.send({ content: part, allowedMentions });
  const embeds = imageEmbeds(response, config.publicUrl);
  if (embeds.length) await channel.send({ embeds, allowedMentions });
}
