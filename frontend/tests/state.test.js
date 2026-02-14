import test from "node:test";
import assert from "node:assert/strict";
import { createState, applyIncrement, toSnapshot } from "../lib/stateModel.js";

test("beads rollover at 108 increments rounds", () => {
  const state = createState();
  applyIncrement(state, 108, "test");
  assert.equal(state.beads, 0);
  assert.equal(state.rounds, 1);
});

test("state restore from snapshot", () => {
  const state = createState();
  applyIncrement(state, 17, "test");
  const snap = toSnapshot(state);
  const restored = createState(snap);
  assert.equal(restored.totalCount, 17);
  assert.equal(restored.beads, 17);
  assert.equal(restored.rounds, 0);
});