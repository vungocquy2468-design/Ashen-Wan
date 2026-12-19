import type { BotConfig } from "../config.js";
import type { ChatResponse } from "./types.js";

export class BackendError extends Error {
  constructor(public readonly status: number) {
    super(`Backend returned HTTP ${status}`);
  }
}

export async function ask(
  config: BotConfig,
  guildId: string,
  userId: string,
  query: string,
  request: typeof fetch = fetch,
  chatChannelId?: string,
): Promise<ChatResponse> {
  const response = await request(new URL("/api/chat/discord", config.backendUrl), {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${config.apiKey}`,
    },
    body: JSON.stringify({ query, guild_id: guildId, discord_user_id: userId, chat_channel_id: chatChannelId }),
    signal: AbortSignal.timeout(600_000),
  });
  if (!response.ok) throw new BackendError(response.status);
  const result = await response.json() as ChatResponse;
  if (typeof result.answer !== "string" || !Array.isArray(result.sources) ||
      !Array.isArray(result.stats) || !Array.isArray(result.warnings) || !Array.isArray(result.images)) {
    throw new Error("Invalid backend response");
  }
  return result;
}

export interface BotState {
  bot_enabled: boolean;
  ask_enabled: boolean;
  chat_channel_id: string | null;
}

export interface Control {
  target: "bot" | "ask";
  action: "on" | "off" | "status";
  channel_id?: string;
}

export async function controlAsk(
  config: BotConfig,
  userId: string,
  control: Control,
  request: typeof fetch = fetch,
): Promise<BotState> {
  const response = await request(new URL("/api/chat/discord/control", config.backendUrl), {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${config.apiKey}`,
    },
    body: JSON.stringify({ guild_id: config.guildId, discord_user_id: userId, ...control }),
    signal: AbortSignal.timeout(15_000),
  });
  return parseAskState(response);
}

export async function getAskState(config: BotConfig, request: typeof fetch = fetch): Promise<BotState> {
  const url = new URL("/api/chat/discord/control", config.backendUrl);
  url.searchParams.set("guild_id", config.guildId);
  const response = await request(url, {
    headers: { Authorization: `Bearer ${config.apiKey}` },
    signal: AbortSignal.timeout(15_000),
  });
  return parseAskState(response);
}

async function parseAskState(response: Response): Promise<BotState> {
  if (!response.ok) throw new BackendError(response.status);
  const result = await response.json() as BotState;
  if (typeof result.bot_enabled !== "boolean" ||
      (result.chat_channel_id !== null && !/^[1-9][0-9]{0,19}$/.test(result.chat_channel_id)) ||
      result.ask_enabled !== (result.bot_enabled && result.chat_channel_id === null)) {
    throw new Error("Invalid ask control response");
  }
  return result;
}
