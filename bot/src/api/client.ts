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
): Promise<ChatResponse> {
  const response = await request(new URL("/api/chat/discord", config.backendUrl), {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${config.apiKey}`,
    },
    body: JSON.stringify({ query, guild_id: guildId, discord_user_id: userId }),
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

export async function controlAsk(
  config: BotConfig,
  userId: string,
  action: "on" | "off" | "status",
  request: typeof fetch = fetch,
): Promise<boolean> {
  const response = await request(new URL("/api/chat/discord/control", config.backendUrl), {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${config.apiKey}`,
    },
    body: JSON.stringify({ guild_id: config.guildId, discord_user_id: userId, action }),
    signal: AbortSignal.timeout(15_000),
  });
  return parseAskState(response);
}

export async function getAskState(config: BotConfig, request: typeof fetch = fetch): Promise<boolean> {
  const url = new URL("/api/chat/discord/control", config.backendUrl);
  url.searchParams.set("guild_id", config.guildId);
  const response = await request(url, {
    headers: { Authorization: `Bearer ${config.apiKey}` },
    signal: AbortSignal.timeout(15_000),
  });
  return parseAskState(response);
}

async function parseAskState(response: Response): Promise<boolean> {
  if (!response.ok) throw new BackendError(response.status);
  const result = await response.json() as { ask_enabled: boolean };
  if (typeof result.ask_enabled !== "boolean") throw new Error("Invalid ask control response");
  return result.ask_enabled;
}
