import { Client, Events, GatewayIntentBits } from "discord.js";
import { loadConfig } from "./config.js";
import { handleInteraction } from "./interactions/handler.js";
import { getAskState } from "./api/client.js";
import { syncAskCommand } from "./commands/registration.js";

const config = loadConfig();
const client = new Client({ intents: [GatewayIntentBits.Guilds] });
client.once(Events.ClientReady, (ready) => console.info(`Ashen Wan online: ${ready.user.tag}`));
client.on(Events.InteractionCreate, (interaction) => {
  void handleInteraction(interaction, config).catch(() => console.error("Discord interaction failed"));
});
client.on(Events.Error, () => console.error("Discord client error"));
for (const signal of ["SIGINT", "SIGTERM"] as const) {
  process.once(signal, () => client.destroy());
}

try {
  await syncAskCommand(config, await getAskState(config));
  await client.login(config.token);
} catch {
  console.error("Discord startup failed. Check backend access and bot configuration.");
  client.destroy();
  process.exitCode = 1;
}
