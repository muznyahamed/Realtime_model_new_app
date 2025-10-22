/* global RTCPeerConnection, RTCSessionDescription */
const logEl = document.getElementById('log');
const connectBtn = document.getElementById('connect');
const disconnectBtn = document.getElementById('disconnect');
const toggleMuteBtn = document.getElementById('toggle-mute');
const voiceSel = document.getElementById('voice');
const modelInput = document.getElementById('model');
const remoteAudio = document.getElementById('remoteAudio');

let pc;
let localStream;
let dataChannel;
let isMuted = false;

function log(msg, obj) {
  const time = new Date().toLocaleTimeString();
  const line = document.createElement('div');
  line.textContent = `[${time}] ${msg}`;
  if (obj) {
    const pre = document.createElement('pre');
    pre.style.whiteSpace = 'pre-wrap';
    pre.textContent = typeof obj === 'string' ? obj : JSON.stringify(obj, null, 2);
    line.appendChild(pre);
  }
  logEl.appendChild(line);
  logEl.scrollTop = logEl.scrollHeight;
}

async function createEphemeralSession({ model, voice }) {
  const res = await fetch('/session', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ model, voice })
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(`Failed to create session: ${res.status} ${JSON.stringify(err)}`);
  }
  return res.json();
}

async function start() {
  connectBtn.disabled = true;
  disconnectBtn.disabled = false;
  toggleMuteBtn.disabled = false;
  log('Requesting mic...');

  localStream = await navigator.mediaDevices.getUserMedia({ audio: true });

  pc = new RTCPeerConnection();

  // Send the user's mic to the model
  localStream.getTracks().forEach(track => pc.addTrack(track, localStream));

  // Receive model audio
  const remoteStream = new MediaStream();
  pc.ontrack = (event) => {
    event.streams[0].getAudioTracks().forEach(track => remoteStream.addTrack(track));
    remoteAudio.srcObject = remoteStream;
  };

  // Optional data channel for debug messages
  dataChannel = pc.createDataChannel('oai-events');
  dataChannel.onmessage = (ev) => log('Model event', ev.data);

  // Create offer with audio receive/send
  const offer = await pc.createOffer({ offerToReceiveAudio: true, offerToReceiveVideo: false });
  await pc.setLocalDescription(offer);

  // Get ephemeral token from server, then send SDP to OpenAI Realtime
  const { client_secret } = await createEphemeralSession({ model: modelInput.value, voice: voiceSel.value });
  if (!client_secret || !client_secret.value) {
    throw new Error('No ephemeral token returned. Check your server/API key.');
  }

  const sdpResponse = await fetch(`https://api.openai.com/v1/realtime?model=${encodeURIComponent(modelInput.value)}`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${client_secret.value}`,
      'Content-Type': 'application/sdp',
      'OpenAI-Beta': 'realtime=v1'
    },
    body: offer.sdp
  });

  if (!sdpResponse.ok) {
    const text = await sdpResponse.text();
    throw new Error(`SDP exchange failed: ${sdpResponse.status} ${text}`);
  }

  const answerSDP = await sdpResponse.text();
  await pc.setRemoteDescription({ type: 'answer', sdp: answerSDP });
  log('Connected to Realtime. Speak now.');
}

async function stop() {
  disconnectBtn.disabled = true;
  toggleMuteBtn.disabled = true;
  connectBtn.disabled = false;
  if (dataChannel) try { dataChannel.close(); } catch (_) {}
  if (pc) try { pc.close(); } catch (_) {}
  if (localStream) localStream.getTracks().forEach(t => t.stop());
  log('Disconnected.');
}

function toggleMute() {
  if (!localStream) return;
  isMuted = !isMuted;
  localStream.getAudioTracks().forEach(t => (t.enabled = !isMuted));
  toggleMuteBtn.textContent = isMuted ? 'Unmute' : 'Mute';
}

connectBtn.addEventListener('click', () => start().catch(err => { log('Error', err.message || err); connectBtn.disabled = false; }));
disconnectBtn.addEventListener('click', () => stop());
toggleMuteBtn.addEventListener('click', () => toggleMute());


