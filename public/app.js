/* global RTCPeerConnection, RTCSessionDescription */
const logEl = document.getElementById('log');
const connectBtn = document.getElementById('connect');
const disconnectBtn = document.getElementById('disconnect');
const toggleMuteBtn = document.getElementById('toggle-mute');
const voiceSel = document.getElementById('voice');
const modelInput = document.getElementById('model');
const remoteAudio = document.getElementById('remoteAudio');
const remindersEl = document.getElementById('reminders');

let pc;
let localStream;
let dataChannel;
let isMuted = false;
let toolCallBuffers = {}; // item_id -> { type, name, argsStr }
let currentConversationId = null;
let conversationStartTime = null;
let conversationLog = []; // Track all messages for this session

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

  // Create a new conversation in the database
  conversationStartTime = Date.now();
  conversationLog = [];
  try {
    const resp = await fetch('/api/conversations', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ session_id: `session_${conversationStartTime}` })
    });
    const data = await resp.json();
    currentConversationId = data.id;
    log(`Conversation ${currentConversationId} started`);
  } catch (e) {
    log('Warning: failed to create conversation in DB', String(e));
  }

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
  dataChannel.onmessage = (ev) => {
    try {
      const event = JSON.parse(ev.data);
      // Log ALL events for debugging
      if (event.type) {
        log(`Event: ${event.type}`, event);
      }
      handleRealtimeEvent(event);
    } catch (_) {
      // Non-JSON messages; just log
      log('Model event', ev.data);
    }
  };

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

  // Save conversation to database before disconnect
  if (currentConversationId && conversationStartTime) {
    const durationSeconds = Math.floor((Date.now() - conversationStartTime) / 1000);
    try {
      await fetch(`/api/conversations/${currentConversationId}/end`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ended_at: new Date().toISOString(),
          duration_seconds: durationSeconds
        })
      });

      // Save all conversation messages
      for (const msg of conversationLog) {
        await fetch(`/api/conversations/${currentConversationId}/messages`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(msg)
        });
      }

      log(`Conversation saved: ${conversationLog.length} messages, ${durationSeconds}s`);

      // Download conversation as text file
      downloadConversationLog();
    } catch (e) {
      log('Warning: failed to save conversation', String(e));
    }
  }

  if (dataChannel) try { dataChannel.close(); } catch (_) {}
  if (pc) try { pc.close(); } catch (_) {}
  if (localStream) localStream.getTracks().forEach(t => t.stop());
  log('Disconnected.');

  currentConversationId = null;
  conversationStartTime = null;
}

function downloadConversationLog() {
  if (conversationLog.length === 0) return;

  let text = `=== Conversation Log ===\n`;
  text += `Started: ${new Date(conversationStartTime).toLocaleString()}\n`;
  text += `Duration: ${Math.floor((Date.now() - conversationStartTime) / 1000)}s\n`;
  text += `Messages: ${conversationLog.length}\n\n`;

  for (const msg of conversationLog) {
    text += `[${msg.timestamp}] ${msg.role.toUpperCase()}:\n${msg.content}\n\n`;
  }

  const blob = new Blob([text], { type: 'text/plain' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `conversation_${currentConversationId}_${Date.now()}.txt`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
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

// Load pending reminders on page load
document.addEventListener('DOMContentLoaded', async () => {
  try {
    const resp = await fetch('/api/reminders');
    const data = await resp.json();
    if (data.reminders && data.reminders.length > 0) {
      log(`Loaded ${data.reminders.length} pending reminders`);
      data.reminders.forEach(r => renderReminder(r, r.id));
    }
  } catch (e) {
    log('Failed to load reminders', String(e));
  }
});

// Load conversation history
document.getElementById('load-history').addEventListener('click', async () => {
  const historyEl = document.getElementById('history');
  historyEl.innerHTML = '<p>Loading...</p>';
  try {
    const resp = await fetch('/api/conversations');
    const data = await resp.json();
    if (!data.conversations || data.conversations.length === 0) {
      historyEl.innerHTML = '<p class="muted">No past conversations found.</p>';
      return;
    }

    historyEl.innerHTML = '';
    for (const conv of data.conversations) {
      const div = document.createElement('div');
      div.style.border = '1px solid #8885';
      div.style.borderRadius = '8px';
      div.style.padding = '8px';
      div.style.margin = '8px 0';
      div.style.cursor = 'pointer';

      const title = document.createElement('div');
      title.style.fontWeight = '600';
      const started = new Date(conv.started_at).toLocaleString();
      const duration = conv.duration_seconds ? `${conv.duration_seconds}s` : 'ongoing';
      title.textContent = `Conversation #${conv.id} - ${started} (${duration})`;

      const viewBtn = document.createElement('button');
      viewBtn.textContent = 'View Messages';
      viewBtn.style.marginTop = '8px';
      viewBtn.onclick = async () => {
        const msgResp = await fetch(`/api/conversations/${conv.id}`);
        const msgData = await msgResp.json();
        showConversationModal(msgData);
      };

      div.appendChild(title);
      div.appendChild(viewBtn);
      historyEl.appendChild(div);
    }
  } catch (e) {
    historyEl.innerHTML = `<p class="muted">Error: ${String(e)}</p>`;
  }
});

function showConversationModal(conversation) {
  const modal = document.createElement('div');
  modal.style.position = 'fixed';
  modal.style.top = '0';
  modal.style.left = '0';
  modal.style.width = '100%';
  modal.style.height = '100%';
  modal.style.background = 'rgba(0,0,0,0.7)';
  modal.style.display = 'flex';
  modal.style.alignItems = 'center';
  modal.style.justifyContent = 'center';
  modal.style.zIndex = '9999';

  const content = document.createElement('div');
  content.style.background = '#fff';
  content.style.color = '#000';
  content.style.padding = '24px';
  content.style.borderRadius = '12px';
  content.style.maxWidth = '80%';
  content.style.maxHeight = '80%';
  content.style.overflow = 'auto';

  const header = document.createElement('h2');
  header.textContent = `Conversation #${conversation.id}`;
  content.appendChild(header);

  const info = document.createElement('p');
  info.textContent = `Started: ${new Date(conversation.started_at).toLocaleString()}`;
  if (conversation.ended_at) {
    info.textContent += ` | Ended: ${new Date(conversation.ended_at).toLocaleString()}`;
  }
  if (conversation.duration_seconds) {
    info.textContent += ` | Duration: ${conversation.duration_seconds}s`;
  }
  content.appendChild(info);

  if (conversation.messages && conversation.messages.length > 0) {
    conversation.messages.forEach(msg => {
      const msgDiv = document.createElement('div');
      msgDiv.style.marginBottom = '12px';
      msgDiv.style.padding = '8px';
      msgDiv.style.background = msg.role === 'user' ? '#e3f2fd' : '#f3e5f5';
      msgDiv.style.borderRadius = '8px';

      const roleSpan = document.createElement('strong');
      roleSpan.textContent = `${msg.role.toUpperCase()}: `;
      msgDiv.appendChild(roleSpan);

      const contentSpan = document.createElement('span');
      contentSpan.textContent = msg.content;
      msgDiv.appendChild(contentSpan);

      content.appendChild(msgDiv);
    });
  } else {
    const noMsg = document.createElement('p');
    noMsg.className = 'muted';
    noMsg.textContent = 'No messages recorded';
    content.appendChild(noMsg);
  }

  const closeBtn = document.createElement('button');
  closeBtn.textContent = 'Close';
  closeBtn.style.marginTop = '16px';
  closeBtn.onclick = () => document.body.removeChild(modal);
  content.appendChild(closeBtn);

  modal.appendChild(content);
  document.body.appendChild(modal);
}

function handleRealtimeEvent(event) {
  if (!event || typeof event !== 'object' || !event.type) return;

  // Track conversation messages
  if (event.type === 'conversation.item.input_audio_transcription.completed') {
    // User speech transcription
    if (event.transcript) {
      conversationLog.push({
        role: 'user',
        content: event.transcript,
        timestamp: new Date().toISOString()
      });
    }
  }

  if (event.type === 'response.audio_transcript.delta' || event.type === 'response.text.delta') {
    // Assistant response text (accumulate deltas)
    const delta = event.delta || event.text || '';
    if (delta) {
      const lastMsg = conversationLog[conversationLog.length - 1];
      if (lastMsg && lastMsg.role === 'assistant' && !lastMsg.complete) {
        lastMsg.content += delta;
      } else {
        conversationLog.push({
          role: 'assistant',
          content: delta,
          timestamp: new Date().toISOString(),
          complete: false
        });
      }
    }
  }

  if (event.type === 'response.audio_transcript.done' || event.type === 'response.text.done') {
    // Mark last assistant message as complete
    const lastMsg = conversationLog[conversationLog.length - 1];
    if (lastMsg && lastMsg.role === 'assistant') {
      lastMsg.complete = true;
      if (event.transcript || event.text) {
        lastMsg.content = event.transcript || event.text;
      }
    }
  }

  // Accumulate tool call arguments and flush on done
  if (event.type === 'response.output_item.added' && event.item && event.item.type === 'function_call') {
    // Initialize buffer for this item
    toolCallBuffers[event.item.id] = {
      type: 'function_call',
      name: event.item.name || '',
      argsStr: ''
    };
    return;
  }

  if (event.type === 'response.function_call_arguments.delta') {
    const itemId = event.item_id;
    if (itemId && toolCallBuffers[itemId]) {
      toolCallBuffers[itemId].argsStr += event.delta || '';
    }
    return;
  }

  if (event.type === 'response.function_call_arguments.done') {
    const itemId = event.item_id;
    if (itemId && toolCallBuffers[itemId]) {
      const buf = toolCallBuffers[itemId];
      if (event.arguments) buf.argsStr = event.arguments;
      flushToolCallIfReminder(buf);
      delete toolCallBuffers[itemId];
    }
    return;
  }

  if (event.type === 'response.output_item.done') {
    const itemId = event.item_id;
    if (itemId && toolCallBuffers[itemId]) {
      const buf = toolCallBuffers[itemId];
      flushToolCallIfReminder(buf);
      delete toolCallBuffers[itemId];
    }
    return;
  }

  // Some implementations send custom tool call wrappers
  if (event.type === 'response.custom_tool_call_input.delta') {
    const itemId = event.item_id;
    if (itemId) {
      if (!toolCallBuffers[itemId]) toolCallBuffers[itemId] = { type: 'custom_tool', name: '', argsStr: '' };
      toolCallBuffers[itemId].argsStr += event.delta || '';
    }
    return;
  }

  if (event.type === 'response.custom_tool_call_input.done') {
    const itemId = event.item_id;
    if (itemId && toolCallBuffers[itemId]) {
      const buf = toolCallBuffers[itemId];
      flushToolCallIfReminder(buf);
      delete toolCallBuffers[itemId];
    }
    return;
  }
}

async function flushToolCallIfReminder(buf) {
  try {
    const args = buf.argsStr ? JSON.parse(buf.argsStr) : {};
    // We only care about our propose_reminder tool
    const name = buf.name || args.name || 'propose_reminder';
    if (name !== 'propose_reminder') return;

    const proposal = {
      title: args.title || '(no title)',
      when_text: args.when_text || '',
      datetime_iso: args.datetime_iso || '',
      confidence: typeof args.confidence === 'number' ? args.confidence : undefined,
      notes: args.notes || '',
      source_text: args.source_text || ''
    };

    // Save reminder to database
    if (currentConversationId) {
      try {
        const resp = await fetch('/api/reminders', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            conversation_id: currentConversationId,
            ...proposal
          })
        });
        const data = await resp.json();
        log(`Reminder saved: ${data.id}`);
      } catch (e) {
        log('Failed to save reminder to DB', String(e));
      }
    }

    renderReminder(proposal);
  } catch (e) {
    log('Failed to parse tool call args', String(e));
  }
}

function renderReminder(proposal, reminderId) {
  const wrap = document.createElement('div');
  wrap.style.border = '1px solid #8885';
  wrap.style.borderRadius = '8px';
  wrap.style.padding = '8px';
  wrap.style.margin = '8px 0';

  const title = document.createElement('div');
  title.style.fontWeight = '600';
  title.textContent = `Reminder: ${proposal.title}`;
  if (reminderId) {
    title.textContent += ` (ID: ${reminderId})`;
  }

  const details = document.createElement('div');
  const whenBits = [];
  if (proposal.when_text) whenBits.push(proposal.when_text);
  if (proposal.datetime_iso) whenBits.push(proposal.datetime_iso);
  const when = whenBits.join('  •  ');
  details.textContent = when || 'No time parsed';

  const extra = document.createElement('div');
  extra.className = 'muted';
  const extras = [];
  if (typeof proposal.confidence === 'number') extras.push(`confidence ${Math.round(proposal.confidence * 100)}%`);
  if (proposal.notes) extras.push(proposal.notes);
  if (proposal.source_text) extras.push(`from: "${proposal.source_text}"`);
  extra.textContent = extras.join('  •  ');

  // Add buttons for managing reminders if ID is available
  if (reminderId) {
    const btnWrap = document.createElement('div');
    btnWrap.style.marginTop = '8px';
    btnWrap.style.display = 'flex';
    btnWrap.style.gap = '8px';

    const completeBtn = document.createElement('button');
    completeBtn.textContent = 'Complete';
    completeBtn.onclick = async () => {
      await fetch(`/api/reminders/${reminderId}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status: 'completed' })
      });
      wrap.remove();
      log(`Reminder ${reminderId} marked complete`);
    };

    const cancelBtn = document.createElement('button');
    cancelBtn.textContent = 'Cancel';
    cancelBtn.onclick = async () => {
      await fetch(`/api/reminders/${reminderId}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status: 'cancelled' })
      });
      wrap.remove();
      log(`Reminder ${reminderId} cancelled`);
    };

    btnWrap.appendChild(completeBtn);
    btnWrap.appendChild(cancelBtn);
    wrap.appendChild(btnWrap);
  }

  wrap.appendChild(title);
  wrap.appendChild(details);
  if (extra.textContent) wrap.appendChild(extra);
  remindersEl.prepend(wrap);
}


