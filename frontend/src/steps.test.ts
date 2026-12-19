import assert from "node:assert/strict";
import { test } from "node:test";
import { parseSteps } from "./steps.ts";

test("removes the step marks and keeps the text", () => {
  assert.deepEqual(parseSteps("STEP 1\nPoach the fish.\nStep 2: Mix.\n3\n01.Boil it.\n2) Fry.\n▢ Serve."), [
    "Poach the fish.", "Mix.", "Boil it.", "Fry.", "Serve.",
  ]);
});

test("keeps the quantities at the start of a line", () => {
  assert.deepEqual(parseSteps("2 eggs go in first.\n1.5 cups of milk.\n30 minutes later, stir."), [
    "2 eggs go in first.", "1.5 cups of milk.", "30 minutes later, stir.",
  ]);
});
