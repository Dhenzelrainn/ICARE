import { requestJson } from '../../../lib/api.js'

const API_ROOT = '/api/superadmin/messages'
const PAGE_SIZE = 20
const PROFILE_ROLES = new Set(['Admin', 'Teacher', 'Student', 'SuperAdmin'])
const PROFILE_STATUSES = new Set(['active', 'inactive', 'archived'])
const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i

function isRecord(value) {
  return value !== null && typeof value === 'object' && !Array.isArray(value)
}

function isUuid(value) {
  return typeof value === 'string' && UUID_PATTERN.test(value)
}

function unavailable() {
  return new Error('Messages are unavailable right now.')
}

function normalizeProfile(profile) {
  if (
    !isRecord(profile)
    || !isUuid(profile.id)
    || typeof profile.username !== 'string'
    || !PROFILE_ROLES.has(profile.role)
    || !PROFILE_STATUSES.has(profile.status)
  ) {
    throw unavailable()
  }

  return {
    id: profile.id,
    username: profile.username,
    role: profile.role,
    status: profile.status,
  }
}

function normalizeMessage(message, conversationId) {
  if (
    !isRecord(message)
    || !isUuid(message.id)
    || message.conversation_id !== conversationId
    || !isUuid(message.sender_id)
    || message.type !== 'text'
    || typeof message.text !== 'string'
    || message.text.length > 2_000
    || typeof message.sent_at !== 'string'
  ) {
    throw unavailable()
  }

  return {
    id: message.id,
    conversation_id: message.conversation_id,
    sender_id: message.sender_id,
    type: 'text',
    text: message.text,
    sent_at: message.sent_at,
  }
}

function normalizeConversation(conversation) {
  if (
    !isRecord(conversation)
    || !isUuid(conversation.conversation_id)
    || !isRecord(conversation.recipient)
  ) {
    throw unavailable()
  }

  let lastMessage = null
  if (conversation.last_message !== null) {
    lastMessage = normalizeMessage(
      conversation.last_message,
      conversation.conversation_id,
    )
  }

  return {
    conversation_id: conversation.conversation_id,
    last_activity_at: typeof conversation.last_activity_at === 'string'
      ? conversation.last_activity_at
      : null,
    recipient: normalizeProfile(conversation.recipient),
    last_message: lastMessage,
  }
}

function normalizeCursor(value, { uuid = false } = {}) {
  if (value === null) return null
  if (
    typeof value !== 'string'
    || (uuid ? !isUuid(value) : !/^\d+$/.test(value))
  ) {
    throw unavailable()
  }
  return value
}

function queryUrl(path, entries) {
  const parameters = new URLSearchParams()
  for (const [name, value] of entries) {
    if (value !== null && value !== undefined) {
      parameters.set(name, value)
    }
  }
  return `${path}?${parameters.toString()}`
}

function readData(payload) {
  if (!isRecord(payload) || !isRecord(payload.data)) {
    throw unavailable()
  }
  return payload.data
}

function normalizePage(data, collectionName, itemNormalizer) {
  if (!Array.isArray(data[collectionName])) throw unavailable()
  return {
    [collectionName]: data[collectionName].map(itemNormalizer),
    next_cursor: normalizeCursor(data.next_cursor),
  }
}

export function createSuperAdminMessagesApi(request = requestJson) {
  return {
    async searchRecipients({ query, cursor = null }) {
      if (typeof query !== 'string') throw unavailable()
      const payload = await request(queryUrl(
        `${API_ROOT}/recipients`,
        [
          ['q', query.trim()],
          ['cursor', cursor],
          ['limit', String(PAGE_SIZE)],
        ],
      ))
      return normalizePage(readData(payload), 'recipients', normalizeProfile)
    },

    async listConversations({ folder, cursor = null }) {
      if (!['inbox', 'archive'].includes(folder)) throw unavailable()
      const payload = await request(queryUrl(
        `${API_ROOT}/conversations`,
        [
          ['folder', folder],
          ['cursor', cursor],
          ['limit', String(PAGE_SIZE)],
        ],
      ))
      return normalizePage(readData(payload), 'conversations', normalizeConversation)
    },

    async searchInboxConversations({ query, cursor = null }) {
      if (typeof query !== 'string') throw unavailable()
      const payload = await request(queryUrl(
        `${API_ROOT}/conversations/search`,
        [
          ['q', query.trim()],
          ['cursor', cursor],
          ['limit', String(PAGE_SIZE)],
        ],
      ))
      return normalizePage(readData(payload), 'conversations', normalizeConversation)
    },

    async listConversationMessages({ conversationId, before = null }) {
      if (!isUuid(conversationId) || (before !== null && !isUuid(before))) {
        throw unavailable()
      }
      const payload = await request(queryUrl(
        `${API_ROOT}/conversations/${encodeURIComponent(conversationId)}/messages`,
        [
          ['before', before],
          ['limit', String(PAGE_SIZE)],
        ],
      ))
      const data = readData(payload)
      if (!Array.isArray(data.messages)) throw unavailable()
      return {
        messages: data.messages.map((message) => (
          normalizeMessage(message, conversationId)
        )),
        next_before: normalizeCursor(data.next_before, { uuid: true }),
      }
    },
  }
}

export const superAdminMessagesApi = createSuperAdminMessagesApi()
