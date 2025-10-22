GPT‑4o Realtime Voice (WebRTC) - Elderly Care Assistant
========================================================

A voice assistant for elderly care that uses `gpt-4o-realtime-preview-2024-12-17` with intelligent reminder detection, conversation logging, and persistent storage.

Features
--------
- Real-time voice conversations with warm, elderly-friendly tone
- Automatic reminder detection and extraction from conversations
- Full conversation logging (user + AI messages)
- SQLite database storage for reminders and conversation history
- Automatic conversation export to text file on disconnect
- View past conversations and pending reminders
- REST API for reminders and conversation management

Prereqs
-------
- Node 18+ (for built‑in `fetch`) or Node 16+ with `undici` (already installed)
- An OpenAI API key with access to Realtime

Setup
-----
1. Create a `.env` file in the project root with:
   
   OPENAI_API_KEY=sk-...
   PORT=3000
   
2. Install dependencies (already in package.json):
   
   npm install
   

Run
---
- Development (auto‑reload):
  
  npm run dev
  
- Open `http://localhost:3000` in your browser.
- Click Connect, allow mic permissions, and speak.
- Use Mute/Unmute and Disconnect as needed.

How it works
------------

### Server Side
- `POST /session` creates ephemeral Realtime tokens with:
  - Elderly-friendly system instructions
  - `propose_reminder` tool for detecting reminder intent
  - Configured for `gpt-4o-realtime-preview-2024-12-17`
- SQLite database stores:
  - Conversations (session ID, timestamps, duration)
  - Messages (user + assistant with timestamps)
  - Reminders (title, when, confidence, status)
- REST API endpoints:
  - `POST /api/conversations` - Start new conversation
  - `PUT /api/conversations/:id/end` - End conversation
  - `GET /api/conversations` - List all conversations
  - `GET /api/conversations/:id` - Get conversation with messages
  - `POST /api/conversations/:id/messages` - Add message
  - `POST /api/reminders` - Add reminder
  - `GET /api/reminders` - List pending reminders
  - `PUT /api/reminders/:id` - Update reminder status

### Browser Side
- WebRTC connection to Realtime API:
  - Captures mic audio with `getUserMedia`
  - Creates `RTCPeerConnection` and exchanges SDP
  - Plays audio responses
  - Receives events via `oai-events` data channel
- Conversation tracking:
  - Creates DB conversation on connect
  - Logs all user and assistant messages
  - Saves conversation and downloads text file on disconnect
- Reminder handling:
  - Listens for `propose_reminder` tool calls
  - Saves reminders to database automatically
  - Shows all pending reminders with Complete/Cancel buttons
- History viewer:
  - Browse past conversations
  - View full message transcripts

Usage Tips
----------
- **Say reminder phrases** like:
  - "Remind me to call my friend tomorrow at 9am"
  - "I have a doctor's appointment next Tuesday at 2pm"
  - "Don't forget to take medication at 8pm"
- The system will automatically detect, extract, and save reminders
- View pending reminders in the "Detected reminders" section
- Mark reminders as Complete or Cancel them
- **Download conversation logs**: Automatically saved to database and downloaded as text file on disconnect
- **View history**: Click "Load Past Conversations" to browse all previous sessions

Notes
-----
- `http://localhost` is a secure context for mic access
- If you get a token error, ensure `OPENAI_API_KEY` is set and has Realtime access
- Default voice is `verse`; change in UI as needed
- Database stored in `data.db` in project root
- Conversation logs track both user speech and AI responses
- All event types are logged to console for debugging

Scripts
-------
- `npm run dev` – start with nodemon
- `npm start` – start without auto reload

Files
-----
- `src/server.js` – Express server, `/session` endpoint, REST API
- `src/db.js` – SQLite database setup and queries
- `public/index.html` – UI with controls, reminders, and history viewer
- `public/app.js` – WebRTC, conversation tracking, reminder parsing
- `data.db` – SQLite database (auto-created on first run)


