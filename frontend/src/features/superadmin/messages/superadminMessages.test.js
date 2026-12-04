import assert from 'node:assert/strict'
import test from 'node:test'
import { createSuperAdminMessagesApi } from './superadminMessages.js'

const profileId = '11111111-1111-4111-8111-111111111111'
const conversationId = '22222222-2222-4222-8222-222222222222'
const messageId = '33333333-3333-4333-8333-333333333333'

function createRequest(payload) {
  const calls = []
  const request = async (path, options) => {
    calls.push({ path, options })
    return payload
  }
  return { calls, request }
}

test('recipient search uses its own endpoint and returns only approved profile fields', async () => {
  const payload = {
    data: {
      recipients: [{
        id: profileId,
        username: 'Morgan',
        role: 'Teacher',
        status: 'archived',
        email: 'not-for-the-ui@example.invalid',
      }],
      next_cursor: '20',
    },
  }
  const { calls, request } = createRequest(payload)
  const api = createSuperAdminMessagesApi(request)

  const result = await api.searchRecipients({
    query: '  Morgan ',
    cursor: '20',
  })

  assert.equal(
    calls[0].path,
    '/api/superadmin/messages/recipients?q=Morgan&cursor=20&limit=20',
  )
  assert.deepEqual(result, {
    recipients: [{
      id: profileId,
      username: 'Morgan',
      role: 'Teacher',
      status: 'archived',
    }],
    next_cursor: '20',
  })
})

test('Inbox and Archive use separate folder queries', async () => {
  const { calls, request } = createRequest({
    data: { conversations: [], next_cursor: null },
  })
  const api = createSuperAdminMessagesApi(request)

  await api.listConversations({ folder: 'inbox' })
  await api.listConversations({ folder: 'archive', cursor: '20' })

  assert.deepEqual(calls.map(({ path }) => path), [
    '/api/superadmin/messages/conversations?folder=inbox&limit=20',
    '/api/superadmin/messages/conversations?folder=archive&cursor=20&limit=20',
  ])
})

test('conversation search uses the Inbox-only search endpoint, not recipient lookup', async () => {
  const { calls, request } = createRequest({
    data: { conversations: [], next_cursor: null },
  })
  const api = createSuperAdminMessagesApi(request)

  await api.searchInboxConversations({ query: '  Taylor ' })

  assert.equal(
    calls[0].path,
    '/api/superadmin/messages/conversations/search?q=Taylor&limit=20',
  )
})

test('thread history uses the selected conversation and before-message cursor', async () => {
  const { calls, request } = createRequest({
    data: {
      messages: [{
        id: messageId,
        conversation_id: conversationId,
        sender_id: profileId,
        type: 'text',
        text: 'A message',
        sent_at: '2026-12-01T12:00:00+00:00',
        delivered_at: null,
        seen_at: null,
      }],
      next_before: messageId,
    },
  })
  const api = createSuperAdminMessagesApi(request)

  const result = await api.listConversationMessages({
    conversationId,
    before: messageId,
  })

  assert.equal(
    calls[0].path,
    `/api/superadmin/messages/conversations/${conversationId}/messages?before=${messageId}&limit=20`,
  )
  assert.deepEqual(result.messages, [{
    id: messageId,
    conversation_id: conversationId,
    sender_id: profileId,
    type: 'text',
    text: 'A message',
    sent_at: '2026-12-01T12:00:00+00:00',
  }])
  assert.equal(result.next_before, messageId)
})

test('recipient API responses with missing approved fields fail safely', async () => {
  const api = createSuperAdminMessagesApi(async () => ({
    data: {
      recipients: [{
        id: profileId,
        username: 'Morgan',
        role: 'Teacher',
      }],
      next_cursor: null,
    },
  }))

  await assert.rejects(
    api.searchRecipients({ query: 'Morgan' }),
    { message: 'Messages are unavailable right now.' },
  )
})
