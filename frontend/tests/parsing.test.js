import test from "node:test";
import assert from "node:assert/strict";
import { countMantraMatches, normalizeText } from "../lib/counting.js";

const mantra = "hare krishna hare krishna krishna krishna hare hare hare rama hare rama rama rama hare hare";

test("normalization strips punctuation and case", () => {
  const normalized = normalizeText(`Hare, Krishna! HARE
RAMA`);
  assert.equal(normalized, "hare krishna hare rama");
});

test("counts full mantra phrases only", () => {
  const transcript = `${mantra} random text ${mantra}`;
  assert.equal(countMantraMatches(transcript, [mantra]), 2);
  assert.equal(countMantraMatches("hare krishna", [mantra]), 0);
});

test("supports configurable mantra list", () => {
  const transcript = "haribol haribol";
  assert.equal(countMantraMatches(transcript, [mantra, "haribol"]), 2);
});
