import assert from "node:assert/strict";
import test from "node:test";
import { commands } from "../src/commands/index.js";

test("guild commands include ask control alongside the existing commands", () => {
  assert.deepEqual([...commands.keys()].sort(), ["about", "ask", "ask-control", "help", "ping"]);
  assert.deepEqual(commands.get("ask")?.data.name, "ask");
  assert.match(JSON.stringify(commands.get("ask")?.data.toJSON()), /"name":"question"/);
  assert.match(JSON.stringify(commands.get("ask-control")?.data.toJSON()), /"value":"off"/);
});
