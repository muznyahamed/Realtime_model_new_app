const Database = require('better-sqlite3');
const path = require('path');

const dbPath = path.join(__dirname, '..', 'data.db');
const db = new Database(dbPath);

// Enable foreign keys and WAL mode for better concurrency
db.pragma('foreign_keys = ON');
db.pragma('journal_mode = WAL');

// Create tables
db.exec(`
  CREATE TABLE IF NOT EXISTS conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    started_at TEXT NOT NULL,
    ended_at TEXT,
    duration_seconds INTEGER,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
  );

  CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id INTEGER NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('user', 'assistant', 'system')),
    content TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    metadata TEXT,
    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
  );

  CREATE TABLE IF NOT EXISTS reminders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id INTEGER,
    title TEXT NOT NULL,
    when_text TEXT,
    datetime_iso TEXT,
    confidence REAL,
    notes TEXT,
    source_text TEXT,
    status TEXT DEFAULT 'pending' CHECK(status IN ('pending', 'completed', 'cancelled')),
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE SET NULL
  );

  CREATE INDEX IF NOT EXISTS idx_conversations_session ON conversations(session_id);
  CREATE INDEX IF NOT EXISTS idx_messages_conversation ON messages(conversation_id);
  CREATE INDEX IF NOT EXISTS idx_reminders_conversation ON reminders(conversation_id);
  CREATE INDEX IF NOT EXISTS idx_reminders_status ON reminders(status);
`);

// Prepared statements for performance
const stmts = {
  // Conversations
  createConversation: db.prepare(`
    INSERT INTO conversations (session_id, started_at)
    VALUES (?, ?)
  `),
  updateConversation: db.prepare(`
    UPDATE conversations
    SET ended_at = ?, duration_seconds = ?
    WHERE id = ?
  `),
  getConversation: db.prepare(`
    SELECT * FROM conversations WHERE id = ?
  `),
  getConversationBySession: db.prepare(`
    SELECT * FROM conversations WHERE session_id = ? ORDER BY id DESC LIMIT 1
  `),
  listConversations: db.prepare(`
    SELECT * FROM conversations ORDER BY started_at DESC LIMIT ?
  `),

  // Messages
  addMessage: db.prepare(`
    INSERT INTO messages (conversation_id, role, content, timestamp, metadata)
    VALUES (?, ?, ?, ?, ?)
  `),
  getMessages: db.prepare(`
    SELECT * FROM messages WHERE conversation_id = ? ORDER BY timestamp ASC
  `),

  // Reminders
  addReminder: db.prepare(`
    INSERT INTO reminders (conversation_id, title, when_text, datetime_iso, confidence, notes, source_text)
    VALUES (?, ?, ?, ?, ?, ?, ?)
  `),
  listReminders: db.prepare(`
    SELECT * FROM reminders WHERE status = 'pending' ORDER BY created_at DESC
  `),
  updateReminderStatus: db.prepare(`
    UPDATE reminders SET status = ? WHERE id = ?
  `),
  getReminder: db.prepare(`
    SELECT * FROM reminders WHERE id = ?
  `)
};

// API functions
function createConversation(sessionId) {
  const result = stmts.createConversation.run(sessionId, new Date().toISOString());
  return result.lastInsertRowid;
}

function updateConversation(conversationId, endedAt, durationSeconds) {
  return stmts.updateConversation.run(endedAt, durationSeconds, conversationId);
}

function getConversation(conversationId) {
  return stmts.getConversation.get(conversationId);
}

function getConversationBySession(sessionId) {
  return stmts.getConversationBySession.get(sessionId);
}

function listConversations(limit = 50) {
  return stmts.listConversations.all(limit);
}

function addMessage(conversationId, role, content, timestamp = null, metadata = null) {
  const ts = timestamp || new Date().toISOString();
  const metaStr = metadata ? JSON.stringify(metadata) : null;
  return stmts.addMessage.run(conversationId, role, content, ts, metaStr);
}

function getMessages(conversationId) {
  return stmts.getMessages.all(conversationId);
}

function addReminder(conversationId, reminderData) {
  const result = stmts.addReminder.run(
    conversationId,
    reminderData.title,
    reminderData.when_text || null,
    reminderData.datetime_iso || null,
    reminderData.confidence || null,
    reminderData.notes || null,
    reminderData.source_text || null
  );
  return result.lastInsertRowid;
}

function listReminders() {
  return stmts.listReminders.all();
}

function updateReminderStatus(reminderId, status) {
  return stmts.updateReminderStatus.run(status, reminderId);
}

function getReminder(reminderId) {
  return stmts.getReminder.get(reminderId);
}

module.exports = {
  db,
  createConversation,
  updateConversation,
  getConversation,
  getConversationBySession,
  listConversations,
  addMessage,
  getMessages,
  addReminder,
  listReminders,
  updateReminderStatus,
  getReminder
};

