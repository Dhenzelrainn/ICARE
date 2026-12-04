import assert from 'node:assert/strict'
import test from 'node:test'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { createServer } from 'vite'

const frontendRoot = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  '../../../..',
)
const viteServer = await createServer({
  root: frontendRoot,
  configFile: path.join(frontendRoot, 'vite.config.js'),
  logLevel: 'silent',
  server: { middlewareMode: true },
})
const {
  ConversationListPane,
  ConversationThreadPane,
  RecipientSearchContent,
} = await viteServer.ssrLoadModule('/src/components/superadmin/messages/SuperAdminMessagesWorkspace.jsx')

const recipient = {
  id: '11111111-1111-4111-8111-111111111111',
  username: 'Morgan',
  role: 'Teacher',
  status: 'archived',
}
const conversation = {
  conversation_id: '22222222-2222-4222-8222-222222222222',
  recipient,
  last_activity_at: '2026-12-01T12:00:00+00:00',
  last_message: null,
}

test.after(async () => viteServer.close())

function render(Component, props) {
  return renderToStaticMarkup(createElement(Component, props))
}

test('Inbox conversation search is separate from recipient search and is hidden in Archive', () => {
  const inbox = render(ConversationListPane, {
    folder: 'inbox',
    conversationQuery: '',
    conversationResult: {
      state: 'ready',
      items: [],
      nextCursor: null,
      loadingMore: false,
      paginationError: '',
    },
  })
  const archive = render(ConversationListPane, {
    folder: 'archive',
    conversationQuery: '',
    conversationResult: {
      state: 'ready',
      items: [],
      nextCursor: null,
      loadingMore: false,
      paginationError: '',
    },
  })

  assert.match(inbox, /Search Inbox conversations/)
  assert.match(inbox, /aria-label="Message folders"/)
  assert.match(inbox, /aria-pressed="true"/)
  assert.match(inbox, /messages-folder-tab--selected/)
  assert.doesNotMatch(inbox, /bg-primary/)
  assert.doesNotMatch(archive, /Search Inbox conversations/)
  assert.match(inbox, /Find a recipient/)
})

test('conversation pagination exposes a labeled next-page action', () => {
  const markup = render(ConversationListPane, {
    folder: 'inbox',
    conversationResult: {
      state: 'ready',
      items: [conversation],
      nextCursor: '20',
      loadingMore: false,
      paginationError: '',
    },
  })

  assert.match(markup, /Load more inbox conversations/)
})

test('conversation rows show the recipient role and archived status without extra profile fields', () => {
  const markup = render(ConversationListPane, {
    folder: 'archive',
    conversationQuery: '',
    conversationResult: {
      state: 'ready',
      items: [{ ...conversation, recipient: { ...recipient, email: 'private@example.invalid' } }],
      nextCursor: null,
      loadingMore: false,
      paginationError: '',
    },
    selectedConversation: conversation,
  })

  assert.match(markup, /Morgan/)
  assert.match(markup, /Teacher/)
  assert.match(markup, /Archived/)
  assert.doesNotMatch(markup, /private@example\.invalid/)
  assert.match(markup, /aria-pressed="true"/)
})

test('Inbox distinguishes an empty list from a search with no matches', () => {
  const empty = render(ConversationListPane, {
    folder: 'inbox',
    conversationQuery: '',
    appliedConversationQuery: '',
    conversationResult: {
      state: 'ready',
      items: [],
      nextCursor: null,
      loadingMore: false,
      paginationError: '',
    },
  })
  const noMatch = render(ConversationListPane, {
    folder: 'inbox',
    conversationQuery: 'Taylor',
    appliedConversationQuery: 'Taylor',
    conversationResult: {
      state: 'ready',
      items: [],
      nextCursor: null,
      loadingMore: false,
      paginationError: '',
    },
  })

  assert.match(empty, /Your Inbox is empty/)
  assert.match(noMatch, /No Inbox conversations match this search/)
})

test('conversation list loading and errors are announced with a retry action', () => {
  const loading = render(ConversationListPane, {
    folder: 'archive',
    conversationResult: { state: 'loading', items: [] },
  })
  const error = render(ConversationListPane, {
    folder: 'archive',
    conversationResult: { state: 'error', items: [] },
  })

  assert.match(loading, /role="status"[^>]*>Loading Archive conversations/)
  assert.match(error, /role="alert"[^>]*><p>Archive conversations are unavailable/)
  assert.match(error, />Try again<\/button>/)
})

test('recipient results show only the approved profile fields and expose pagination', () => {
  const markup = render(RecipientSearchContent, {
    query: 'Morgan',
    result: {
      state: 'ready',
      items: [{ ...recipient, email: 'private@example.invalid' }],
      nextCursor: '20',
      loadingMore: false,
      paginationError: '',
    },
  })

  assert.match(markup, /Search portal profiles/)
  assert.match(markup, /Morgan/)
  assert.match(markup, /Teacher/)
  assert.match(markup, /Archived/)
  assert.match(markup, /Load more profiles/)
  assert.doesNotMatch(markup, /private@example\.invalid/)
})

test('recipient loading, no-match, and error states are accessible', () => {
  const loading = render(RecipientSearchContent, {
    query: 'Morgan',
    result: { state: 'loading', items: [] },
  })
  const noMatch = render(RecipientSearchContent, {
    query: 'Unknown',
    result: { state: 'ready', items: [] },
  })
  const error = render(RecipientSearchContent, {
    query: 'Morgan',
    result: { state: 'error', items: [] },
  })

  assert.match(loading, /role="status"[^>]*>Searching portal profiles/)
  assert.match(noMatch, /No portal profiles match this search/)
  assert.match(error, /role="alert"[^>]*><p>Profiles are unavailable/)
  assert.match(error, />Try again<\/button>/)
})

test('thread history escapes message text and offers older-page navigation', () => {
  const markup = render(ConversationThreadPane, {
    conversation,
    result: {
      state: 'ready',
      messages: [{
        id: '33333333-3333-4333-8333-333333333333',
        conversation_id: conversation.conversation_id,
        sender_id: recipient.id,
        type: 'text',
        text: '<script>not markup</script>',
        sent_at: '2026-12-01T12:00:00+00:00',
      }],
      nextBefore: '33333333-3333-4333-8333-333333333333',
      loadingOlder: false,
      olderPageError: '',
    },
  })

  assert.match(markup, /&lt;script&gt;not markup&lt;\/script&gt;/)
  assert.doesNotMatch(markup, /<script>not markup/)
  assert.match(markup, /Load older messages/)
  assert.match(markup, /Morgan/)
})

test('thread shows selected-recipient state without creating a conversation', () => {
  const markup = render(ConversationThreadPane, {
    conversation: null,
    selectedRecipient: recipient,
    result: { state: 'idle', messages: [] },
  })

  assert.match(markup, /Morgan/)
  assert.match(markup, /Teacher/)
  assert.match(markup, /Archived/)
  assert.match(markup, /Message composition is not available in this view yet/)
})
