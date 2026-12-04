export function createInitialMessagesWorkspaceState() {
  return {
    folder: 'inbox',
    selectedConversation: null,
    selectedRecipient: null,
    mobilePane: 'list',
  }
}

export function reduceMessagesWorkspace(state, action) {
  if (!state || !action || typeof action.type !== 'string') return state

  switch (action.type) {
    case 'select-folder':
      if (!['inbox', 'archive'].includes(action.folder)) return state
      return {
        ...state,
        folder: action.folder,
        selectedConversation: null,
        selectedRecipient: null,
        mobilePane: 'list',
      }
    case 'select-conversation':
      if (!action.conversation?.conversation_id) return state
      return {
        ...state,
        selectedConversation: action.conversation,
        selectedRecipient: null,
        mobilePane: 'thread',
      }
    case 'select-recipient':
      if (!action.recipient?.id) return state
      return {
        ...state,
        selectedConversation: null,
        selectedRecipient: action.recipient,
        mobilePane: 'thread',
      }
    case 'back-to-list':
      return { ...state, mobilePane: 'list' }
    case 'clear-selection':
      return {
        ...state,
        selectedConversation: null,
        selectedRecipient: null,
        mobilePane: 'list',
      }
    default:
      return state
  }
}

function appendUnique(existing, incoming, idField) {
  const seen = new Set(existing.map((item) => item[idField]))
  const merged = [...existing]
  for (const item of incoming) {
    if (seen.has(item[idField])) continue
    seen.add(item[idField])
    merged.push(item)
  }
  return merged
}

export function mergeConversationPage(existing, incoming) {
  return appendUnique(existing, incoming, 'conversation_id')
}

export function mergeRecipientPage(existing, incoming) {
  return appendUnique(existing, incoming, 'id')
}

export function mergeOlderMessages(current, older) {
  return appendUnique([], [...older, ...current], 'id')
}
