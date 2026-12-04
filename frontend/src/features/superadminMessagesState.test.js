import assert from 'node:assert/strict'
import test from 'node:test'
import {
  createInitialMessagesWorkspaceState,
  mergeConversationPage,
  mergeOlderMessages,
  mergeRecipientPage,
  reduceMessagesWorkspace,
} from './superadminMessagesState.js'

const conversation = {
  conversation_id: '22222222-2222-4222-8222-222222222222',
  recipient: {
    id: '11111111-1111-4111-8111-111111111111',
    username: 'Morgan',
    role: 'Teacher',
    status: 'active',
  },
  last_activity_at: '2026-12-01T12:00:00+00:00',
  last_message: null,
}

const recipient = conversation.recipient

test('opening a conversation moves the workspace to its thread', () => {
  const state = reduceMessagesWorkspace(
    createInitialMessagesWorkspaceState(),
    { type: 'select-conversation', conversation },
  )

  assert.equal(state.selectedConversation, conversation)
  assert.equal(state.selectedRecipient, null)
  assert.equal(state.mobilePane, 'thread')
})

test('back-to-list returns to the list without losing the selected conversation', () => {
  const selected = reduceMessagesWorkspace(
    createInitialMessagesWorkspaceState(),
    { type: 'select-conversation', conversation },
  )

  const state = reduceMessagesWorkspace(selected, { type: 'back-to-list' })

  assert.equal(state.mobilePane, 'list')
  assert.equal(state.selectedConversation, conversation)
})

test('selecting a recipient does not create or select a conversation', () => {
  const state = reduceMessagesWorkspace(
    createInitialMessagesWorkspaceState(),
    { type: 'select-recipient', recipient },
  )

  assert.equal(state.selectedRecipient, recipient)
  assert.equal(state.selectedConversation, null)
  assert.equal(state.mobilePane, 'thread')
})

test('switching folders clears the selected thread and recipient', () => {
  const selected = reduceMessagesWorkspace(
    createInitialMessagesWorkspaceState(),
    { type: 'select-conversation', conversation },
  )

  const state = reduceMessagesWorkspace(selected, {
    type: 'select-folder',
    folder: 'archive',
  })

  assert.equal(state.folder, 'archive')
  assert.equal(state.selectedConversation, null)
  assert.equal(state.selectedRecipient, null)
  assert.equal(state.mobilePane, 'list')
})

test('conversation and recipient pages append new IDs without duplicating prior rows', () => {
  const other = { ...conversation, conversation_id: '44444444-4444-4444-8444-444444444444' }
  const otherRecipient = { ...recipient, id: '55555555-5555-4555-8555-555555555555' }

  assert.deepEqual(
    mergeConversationPage([conversation], [conversation, other, other]),
    [conversation, other],
  )
  assert.deepEqual(
    mergeRecipientPage([recipient], [recipient, otherRecipient, otherRecipient]),
    [recipient, otherRecipient],
  )
})

test('older message pages prepend in chronological order without duplicate IDs', () => {
  const earlier = { id: '66666666-6666-4666-8666-666666666666', text: 'Earlier' }
  const current = { id: '77777777-7777-4777-8777-777777777777', text: 'Current' }

  assert.deepEqual(
    mergeOlderMessages([current], [earlier, earlier, current, current]),
    [earlier, current],
  )
})
