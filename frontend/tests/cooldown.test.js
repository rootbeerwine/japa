import test from "node:test";
import assert from "node:assert/strict";
import { resolveChunkIncrements } from "../lib/counting.js";

const baseSettings = {
  minConfidence: 0.5,
  noiseGateChars: 10,
  maxPerMinute: 20,
  cooldownSeconds: 2.5,
  maxPerChunk: 3,
  multiCount: false,
  mantras: ["hare krishna hare krishna krishna krishna hare hare hare rama hare rama rama rama hare hare"],
};

test("cooldown blocks rapid increments", () => {
  const first = resolveChunkIncrements({
    transcript: baseSettings.mantras[0],
    confidence: 0.8,
    settings: baseSettings,
    timestamps: { now: 10_000, lastIncrementAt: 0 },
    priorWindowIncrements: 0,
  });
  assert.equal(first, 1);

  const blocked = resolveChunkIncrements({
    transcript: baseSettings.mantras[0],
    confidence: 0.9,
    settings: baseSettings,
    timestamps: { now: 11_000, lastIncrementAt: 10_000 },
    priorWindowIncrements: 1,
  });
  assert.equal(blocked, 0);
});

test("multi count honors max per chunk", () => {
  const settings = { ...baseSettings, multiCount: true, maxPerChunk: 2 };
  const transcript = `${baseSettings.mantras[0]} ${baseSettings.mantras[0]} ${baseSettings.mantras[0]}`;
  const increments = resolveChunkIncrements({
    transcript,
    confidence: 0.9,
    settings,
    timestamps: { now: 20_000, lastIncrementAt: 0 },
    priorWindowIncrements: 0,
  });
  assert.equal(increments, 2);
});