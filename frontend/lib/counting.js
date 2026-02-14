export const DEFAULT_MANTRA = "hare krishna hare krishna krishna krishna hare hare hare rama hare rama rama rama hare hare";

export function normalizeText(input) {
  return (input || "")
    .toLowerCase()
    .replace(/[^a-z\s]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

export function countMantraMatches(transcript, mantraList) {
  const normalizedTranscript = normalizeText(transcript);
  if (!normalizedTranscript) {
    return 0;
  }

  let total = 0;
  for (const raw of mantraList) {
    const mantra = normalizeText(raw);
    if (!mantra) {
      continue;
    }

    let index = 0;
    while (index >= 0) {
      index = normalizedTranscript.indexOf(mantra, index);
      if (index >= 0) {
        total += 1;
        index += mantra.length;
      }
    }
  }

  return total;
}

export function resolveChunkIncrements({
  transcript,
  confidence,
  settings,
  timestamps,
  priorWindowIncrements,
}) {
  const now = timestamps.now;
  const lastIncrementAt = timestamps.lastIncrementAt;

  if (confidence < settings.minConfidence) {
    return 0;
  }

  if ((transcript || "").length < settings.noiseGateChars) {
    return 0;
  }

  const rawMatches = countMantraMatches(transcript, settings.mantras);
  if (rawMatches === 0) {
    return 0;
  }

  const cooldownMs = settings.cooldownSeconds * 1000;
  if (lastIncrementAt && now - lastIncrementAt < cooldownMs) {
    return 0;
  }

  const maxPerChunk = settings.multiCount ? settings.maxPerChunk : 1;
  const chunkCapped = Math.min(rawMatches, maxPerChunk);

  const roomInMinute = Math.max(0, settings.maxPerMinute - priorWindowIncrements);
  return Math.max(0, Math.min(chunkCapped, roomInMinute));
}