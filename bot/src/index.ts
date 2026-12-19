import { Client, Events, GatewayIntentBits, Options } from "discord.js";
import { loadConfig, type BotRuntime } from "./config.js";
import { handleInteraction } from "./interactions/handler.js";
import { getAskState } from "./api/client.js";
import { syncAskCommand } from "./commands/registration.js";
import { handleMessage } from "./interactions/message.js";

let client: Client;
const config: BotRuntime = {
  ...loadConfig(),
  chatChannelId: null,
  async ensureMessageGateway() {
    if (!client.options.intents.has(GatewayIntentBits.MessageContent)) {
      // Intents are fixed at login. Keep the old connection until the new one is ready.
      client = await connect(true);
    }
  },
};

async function connect(messages: boolean): Promise<Client> {
  const intents = [GatewayIntentBits.Guilds];
  if (messages) intents.push(GatewayIntentBits.GuildMessages, GatewayIntentBits.MessageContent);
  const next = new Client({
    intents,
    makeCache: Options.cacheWithLimits({ ...Options.DefaultMakeCacheSettings, MessageManager: 0 }),
  });
  let activeInteractions = 0;
  next.on(Events.Error, () => console.error("Discord client error"));
  next.on(Events.InteractionCreate, async (interaction) => {
    if (next !== client) return;
    activeInteractions++;
    try {
      await handleInteraction(interaction, config);
    } catch {
      console.error("Discord interaction failed");
    } finally {
      // Finish replies already in flight before retiring the slash-only connection.
      activeInteractions--;
      if (next !== client && !activeInteractions) await next.destroy();
    }
  });
  next.on(Events.MessageCreate, (message) => {
    if (next === client) {
      void handleMessage(message, config).catch(() => console.error("Discord message handling failed"));
    }
  });
  await next.login(config.token);
  console.info(messages ? "Ashen Wan online with message intent" : "Ashen Wan online with slash commands");
  return next;
}

for (const signal of ["SIGINT", "SIGTERM"] as const) {
  process.once(signal, () => client?.destroy());
}

try {
  const state = await getAskState(config);
  config.chatChannelId = state.chat_channel_id;
  await syncAskCommand(config, state.ask_enabled);
  try {
    client = await connect(Boolean(state.chat_channel_id));
  } catch (error) {
    if (!state.chat_channel_id) throw error;
    console.error("Chat unavailable. Check Message Content Intent. Starting with slash controls.");
    client = await connect(false);
  }
} catch {
  console.error("Discord startup failed. Check backend access and bot configuration.");
  process.exitCode = 1;
}
