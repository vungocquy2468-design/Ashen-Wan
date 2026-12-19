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
