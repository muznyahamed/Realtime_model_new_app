const express = require('express');
const cors = require('cors');
const path = require('path');
require('dotenv').config();

// Prefer global fetch if available (Node 18+), fallback to undici
const undici = (() => {
  try {
    // eslint-disable-next-line import/no-extraneous-dependencies
    return require('undici');
  } catch (_) {
    return null;
  }
})();
const doFetch = (typeof fetch === 'function' ? fetch : undici && undici.fetch);

if (!doFetch) {
  // Very old Node versions
  throw new Error('A fetch implementation is required (Node 18+ or install undici).');
}

const app = express();
const PORT = process.env.PORT || 3000;

app.use(cors());
app.use(express.json());
app.use(express.urlencoded({ extended: true }));

// Serve static frontend
const publicDir = path.join(__dirname, '..', 'public');
app.use(express.static(publicDir));

app.get('/health', (_req, res) => {
  res.json({ ok: true });
});

// Issues an ephemeral Realtime session token using your server-side API key
app.post('/session', async (req, res) => {
  const apiKey = process.env.OPENAI_API_KEY;
  if (!apiKey) {
    return res.status(400).json({ error: 'Missing OPENAI_API_KEY in .env' });
  }

  const model = (req.body && req.body.model) || 'gpt-4o-realtime-preview-2024-12-17';
  const voice = (req.body && req.body.voice) || 'verse';
  const instructions = (req.body && req.body.instructions) ||
    'You are a concise, friendly voice assistant. Speak clearly and briefly.';

  try {
    const response = await doFetch('https://api.openai.com/v1/realtime/sessions', {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${apiKey}`,
        'Content-Type': 'application/json',
        'OpenAI-Beta': 'realtime=v1',
      },
      body: JSON.stringify({ model, voice, instructions }),
    });

    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      return res.status(response.status).json({
        error: 'Failed to create Realtime session',
        details: data,
      });
    }

    return res.json(data);
  } catch (error) {
    return res.status(500).json({ error: 'Unexpected error creating session', details: String(error) });
  }
});

// Fallback to index.html for root
app.get('/', (_req, res) => {
  res.sendFile(path.join(publicDir, 'index.html'));
});

app.listen(PORT, () => {
  // eslint-disable-next-line no-console
  console.log(`Server listening on http://localhost:${PORT}`);
});


