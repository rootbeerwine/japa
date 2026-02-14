import "dotenv/config";
import express from "express";
import cors from "cors";
import multer from "multer";
import rateLimit from "express-rate-limit";
import OpenAI from "openai";
import path from "node:path";
import fs from "node:fs";
import { fileURLToPath } from "node:url";

const app = express();
const port = Number(process.env.PORT || 8787);
const hasApiKey = Boolean(process.env.OPENAI_API_KEY);

const client = hasApiKey ? new OpenAI({ apiKey: process.env.OPENAI_API_KEY }) : null;

app.use(cors({ origin: true }));
app.use(express.json({ limit: "1mb" }));

const limiter = rateLimit({
  windowMs: 60 * 1000,
  max: 40,
  standardHeaders: true,
  legacyHeaders: false,
});

app.use("/api", limiter);

const upload = multer({
  storage: multer.memoryStorage(),
  limits: {
    fileSize: 4 * 1024 * 1024,
    files: 1,
  },
});

app.get("/api/health", (_req, res) => {
  res.json({ ok: true, hasApiKey });
});

function confidenceFromSegments(segments, transcript) {
  const valid = (segments || [])
    .map((s) => Number(s.avg_logprob))
    .filter((v) => Number.isFinite(v));

  if (valid.length > 0) {
    const avg = valid.reduce((sum, v) => sum + v, 0) / valid.length;
    const normalized = Math.max(0, Math.min(1, 1 + avg / 3));
    return Number(normalized.toFixed(3));
  }

  const words = String(transcript || "").trim().split(/\s+/).filter(Boolean).length;
  const proxy = Math.max(0.2, Math.min(0.95, words / 24));
  return Number(proxy.toFixed(3));
}

app.post("/api/transcribe", upload.single("audio"), async (req, res) => {
  if (!client) {
    return res.status(503).json({ error: "Server missing OPENAI_API_KEY" });
  }

  if (!req.file) {
    return res.status(400).json({ error: "Missing audio file field: audio" });
  }

  try {
    const audioFile = new File([req.file.buffer], req.file.originalname || "chunk.webm", {
      type: req.file.mimetype || "audio/webm",
    });

    const result = await client.audio.transcriptions.create({
      model: process.env.TRANSCRIBE_MODEL || "gpt-4o-mini-transcribe",
      file: audioFile,
      response_format: "verbose_json",
      language: "en",
    });

    const transcript = String(result.text || "").trim();
    const confidence = confidenceFromSegments(result.segments, transcript);

    return res.json({
      transcript,
      confidence,
      duration: result.duration,
    });
  } catch (error) {
    return res.status(500).json({
      error: "transcription_failed",
      message: error?.message || "Unknown transcription error",
    });
  }
});

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const frontendDir = path.resolve(__dirname, "..", "frontend");

if (fs.existsSync(path.join(frontendDir, "index.html"))) {
  app.use(express.static(frontendDir));

  app.get("*", (req, res, next) => {
    if (req.path.startsWith("/api/")) {
      return next();
    }
    return res.sendFile(path.join(frontendDir, "index.html"));
  });
}

app.listen(port, () => {
  console.log(`Japa backend listening on http://localhost:${port}`);
});
