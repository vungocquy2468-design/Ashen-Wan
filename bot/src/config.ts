export interface BotConfig {
  token: string;
  applicationId: string;
  guildId: string;
  apiKey: string;
  backendUrl: URL;
  publicUrl: URL;
  adminOnly: boolean;
  adminIds: ReadonlySet<string>;
}

export interface BotRuntime extends BotConfig {
  chatChannelId: string | null;
  ensureMessageGateway(): Promise<void>;
}

function required(env: NodeJS.ProcessEnv, name: string): string {
  const value = env[name]?.trim();
  if (!value) throw new Error(`${name} is required`);
  return value;
}

function snowflake(env: NodeJS.ProcessEnv, name: string): string {
  const value = required(env, name);
  if (!/^[1-9][0-9]{0,19}$/.test(value)) throw new Error(`${name} is invalid`);
  return value;
}

function httpUrl(value: string, name: string): URL {
  const url = new URL(value);
  if (!["http:", "https:"].includes(url.protocol) || url.username || url.password ||
      url.search || url.hash || url.pathname !== "/") {
    throw new Error(`${name} must be an HTTP(S) origin`);
  }
  return url;
}

export function loadConfig(env: NodeJS.ProcessEnv = process.env): BotConfig {
  const apiKey = required(env, "DISCORD_BOT_API_KEY");
  if (!/^[A-Za-z0-9_-]{32,256}$/.test(apiKey)) throw new Error("DISCORD_BOT_API_KEY is invalid");
  const adminOnly = !["false", "0", "off", "no", "f", "n"].includes(
    (env.DISCORD_BOT_ADMIN_ONLY || "true").trim().toLowerCase());
  const adminIds = new Set((env.ADMIN_DISCORD_IDS || "").split(",").map((id) => id.trim()).filter(Boolean));
  return {
    token: required(env, "DISCORD_TOKEN"),
    applicationId: snowflake(env, "DISCORD_CLIENT_ID"),
    guildId: snowflake(env, "DISCORD_GUILD_ID"),
    apiKey,
    backendUrl: httpUrl(env.BACKEND_URL || "http://backend:18000", "BACKEND_URL"),
    publicUrl: httpUrl(env.DISCORD_BOT_PUBLIC_URL || "https://ashenwan.io.vn", "DISCORD_BOT_PUBLIC_URL"),
    adminOnly,
    adminIds,
  };
}
