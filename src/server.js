const express = require('express');
const cors = require('cors');
const path = require('path');
require('dotenv').config();
const {
  createConversation,
  updateConversation,
  getConversation,
  listConversations,
  addMessage,
  getMessages,
  addReminder,
  listReminders,
  updateReminderStatus
} = require('./db');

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
    [
      'You are a warm, patient voice companion for older adults.',
      'Speak slowly, clearly, and kindly in short sentences.',
      'Acknowledge feelings and be encouraging. Avoid jargon.',
      'Primary goals after each user turn:',
      '1) Provide a concise, friendly spoken reply.',
      '2) Detect if the user asked to remember or remind something (e.g., "remind me", schedules, meds, calls, appointments).',
      '3) If there is reminder intent, call the propose_reminder tool ONCE with best-guess details.',
      'Only call the tool if there truly is reminder intent; otherwise do not call any tool.',
    ].join(' ');

  try {
    const response = await doFetch('https://api.openai.com/v1/realtime/sessions', {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${apiKey}`,
        'Content-Type': 'application/json',
        'OpenAI-Beta': 'realtime=v1',
      },
      body: JSON.stringify({
        model,
        voice,
        instructions,
        modalities: ['audio', 'text'],
        turn_detection: { type: 'server_vad' },
        tool_choice: 'auto',
        tools: [
          {
            type: 'function',
            name: 'propose_reminder',
            description: 'Call when the user expresses reminder intent. Extract a concise title and when to remind. Provide ISO time if clear.',
            parameters: {
              type: 'object',
              properties: {
                title: { type: 'string', description: 'What to remind about, concise user-facing text.' },
                when_text: { type: 'string', description: 'Natural language when (e.g., "tomorrow 9am").' },
                datetime_iso: { type: 'string', description: 'ISO 8601 timestamp if confidently parsed; otherwise empty.' },
                confidence: { type: 'number', minimum: 0, maximum: 1, description: 'Confidence that this is a correct reminder.' },
                notes: { type: 'string', description: 'Optional extra context to help the user remember.' },
                source_text: { type: 'string', description: 'Optional original phrase fragment indicating reminder intent.' }
              },
              required: ['title'],
              additionalProperties: false
            }
          }
        ]
      }),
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

// ===== Conversation & Reminder API Endpoints =====

// Create a new conversation session
app.post('/api/conversations', (req, res) => {
  try {
    const sessionId = req.body.session_id || `session_${Date.now()}`;
    const conversationId = createConversation(sessionId);
    res.json({ id: conversationId, session_id: sessionId });
  } catch (error) {
    res.status(500).json({ error: String(error) });
  }
});

// End a conversation session
app.put('/api/conversations/:id/end', (req, res) => {
  try {
    const { id } = req.params;
    const { ended_at, duration_seconds } = req.body;
    updateConversation(id, ended_at || new Date().toISOString(), duration_seconds || 0);
    res.json({ ok: true });
  } catch (error) {
    res.status(500).json({ error: String(error) });
  }
});

// Get conversation details with messages
app.get('/api/conversations/:id', (req, res) => {
  try {
    const { id } = req.params;
    const conversation = getConversation(id);
    if (!conversation) {
      return res.status(404).json({ error: 'Conversation not found' });
    }
    const messages = getMessages(id);
    res.json({ ...conversation, messages });
  } catch (error) {
    res.status(500).json({ error: String(error) });
  }
});

// List all conversations
app.get('/api/conversations', (_req, res) => {
  try {
    const conversations = listConversations(100);
    res.json({ conversations });
  } catch (error) {
    res.status(500).json({ error: String(error) });
  }
});

// Add a message to a conversation
app.post('/api/conversations/:id/messages', (req, res) => {
  try {
    const { id } = req.params;
    const { role, content, timestamp, metadata } = req.body;
    if (!role || !content) {
      return res.status(400).json({ error: 'role and content are required' });
    }
    addMessage(id, role, content, timestamp, metadata);
    res.json({ ok: true });
  } catch (error) {
    res.status(500).json({ error: String(error) });
  }
});

// Add a reminder
app.post('/api/reminders', (req, res) => {
  try {
    const { conversation_id, ...reminderData } = req.body;
    if (!reminderData.title) {
      return res.status(400).json({ error: 'title is required' });
    }
    const reminderId = addReminder(conversation_id || null, reminderData);
    res.json({ id: reminderId });
  } catch (error) {
    res.status(500).json({ error: String(error) });
  }
});

// List all pending reminders
app.get('/api/reminders', (_req, res) => {
  try {
    const reminders = listReminders();
    res.json({ reminders });
  } catch (error) {
    res.status(500).json({ error: String(error) });
  }
});

// Update reminder status
app.put('/api/reminders/:id', (req, res) => {
  try {
    const { id } = req.params;
    const { status } = req.body;
    if (!['pending', 'completed', 'cancelled'].includes(status)) {
      return res.status(400).json({ error: 'Invalid status' });
    }
    updateReminderStatus(id, status);
    res.json({ ok: true });
  } catch (error) {
    res.status(500).json({ error: String(error) });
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


