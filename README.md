GPT‑4o Realtime Voice (WebRTC)
================================

A minimal Node + Express server and browser UI to speak to `gpt-4o-realtime-preview-2024-12-17` with your microphone and hear the model reply through your speakers.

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
- The server exposes `POST /session` which creates an ephemeral Realtime session token using your server‑side API key:
  - Calls `POST https://api.openai.com/v1/realtime/sessions` with header `OpenAI-Beta: realtime=v1` and body `{ model, voice, instructions }`.
  - Returns a short‑lived `client_secret.value` token the browser can use.
- The browser:
  - Captures mic audio with `getUserMedia`
  - Creates a `RTCPeerConnection`, adds mic track, and offers to receive audio
  - Sends its SDP offer to `POST /v1/realtime?model=...` with the ephemeral token
  - Applies the model’s SDP answer and plays the incoming audio in an `<audio>` element

Notes
-----
- `http://localhost` is a secure context for mic access.
- If you get a token error, ensure `OPENAI_API_KEY` is set and has Realtime access.
- Change the voice/model in the UI as desired; default voice is `verse`.

Scripts
-------
- `npm run dev` – start with nodemon
- `npm start` – start without auto reload

Files
-----
- `src/server.js` – Express server and `/session` endpoint
- `public/index.html` – Simple controls and audio element
- `public/app.js` – WebRTC setup, mic capture, Realtime connect


