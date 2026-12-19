import assert from "node:assert/strict";
import test from "node:test";
import { commands } from "../src/commands/index.js";

test("guild commands include the four supported commands", () => {
  assert.deepEqual([...commands.keys()].sort(), ["about", "ask", "help", "ping"]);
  assert.deepEqual(commands.get("ask")?.data.name, "ask");
  assert.match(JSON.stringify(commands.get("ask")?.data.toJSON()), /"name":"question"/);
});
