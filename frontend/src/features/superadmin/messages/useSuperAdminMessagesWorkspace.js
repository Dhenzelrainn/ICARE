import { useEffect, useReducer, useRef, useState } from 'react'
import {
  createInitialMessagesWorkspaceState,
  mergeConversationPage,
  mergeOlderMessages,
  mergeRecipientPage,
  reduceMessagesWorkspace,
} from './superadminMessagesState.js'
import { superAdminMessagesApi } from './superadminMessages.js'

function initialListResult(state = 'idle') {
  return {
    state,
    items: [],
    nextCursor: null,
    loadingMore: false,
    paginationError: '',
  }
}

function initialThreadResult(state = 'idle') {
  return {
    state,
    messages: [],
    nextBefore: null,
    loadingOlder: false,
    olderPageError: '',
  }
}

export function useSuperAdminMessagesWorkspace(api = superAdminMessagesApi) {
  const [workspace, dispatch] = useReducer(
    reduceMessagesWorkspace,
    undefined,
    createInitialMessagesWorkspaceState,
  )
  const [conversationQuery, setConversationQuery] = useState('')
  const [appliedConversationQuery, setAppliedConversationQuery] = useState('')
  const [conversationRetry, setConversationRetry] = useState(0)
  const [conversationResult, setConversationResult] = useState(() => (
    initialListResult('loading')
  ))
  const [recipientQuery, setRecipientQuery] = useState('')
  const [appliedRecipientQuery, setAppliedRecipientQuery] = useState('')
  const [recipientRetry, setRecipientRetry] = useState(0)
  const [recipientResult, setRecipientResult] = useState(initialListResult)
  const [threadRetry, setThreadRetry] = useState(0)
  const [threadResult, setThreadResult] = useState(initialThreadResult)
  const selectedConversationId = workspace.selectedConversation?.conversation_id
  const selectedConversationIdRef = useRef(null)
  const conversationGenerationRef = useRef(0)
  const recipientGenerationRef = useRef(0)
  const threadGenerationRef = useRef(0)

  useEffect(() => {
    let active = true
    const generation = ++conversationGenerationRef.current

    const load = workspace.folder === 'inbox' && appliedConversationQuery.trim()
      ? api.searchInboxConversations({
        query: appliedConversationQuery,
      })
      : api.listConversations({ folder: workspace.folder })

    load.then((page) => {
      if (!active || generation !== conversationGenerationRef.current) return
      setConversationResult({
        ...initialListResult('ready'),
        items: page.conversations,
        nextCursor: page.next_cursor,
      })
    }).catch(() => {
      if (active && generation === conversationGenerationRef.current) {
        setConversationResult(initialListResult('error'))
      }
    })

    return () => {
      active = false
    }
  }, [
    api,
    appliedConversationQuery,
    conversationRetry,
    workspace.folder,
  ])

  useEffect(() => {
    let active = true
    const generation = ++recipientGenerationRef.current
    const query = appliedRecipientQuery.trim()
    if (!query) return () => {
      active = false
    }

    api.searchRecipients({ query }).then((page) => {
      if (!active || generation !== recipientGenerationRef.current) return
      setRecipientResult({
        ...initialListResult('ready'),
        items: page.recipients,
        nextCursor: page.next_cursor,
      })
    }).catch(() => {
      if (active && generation === recipientGenerationRef.current) {
        setRecipientResult(initialListResult('error'))
      }
    })

    return () => {
      active = false
    }
  }, [api, appliedRecipientQuery, recipientRetry])

  useEffect(() => {
    let active = true
    const generation = ++threadGenerationRef.current
    if (!selectedConversationId) return () => {
      active = false
    }
    api.listConversationMessages({
      conversationId: selectedConversationId,
    }).then((page) => {
      if (!active || generation !== threadGenerationRef.current) return
      setThreadResult({
        ...initialThreadResult('ready'),
        messages: page.messages,
        nextBefore: page.next_before,
      })
    }).catch(() => {
      if (active && generation === threadGenerationRef.current) {
        setThreadResult(initialThreadResult('error'))
      }
    })

    return () => {
      active = false
    }
  }, [api, selectedConversationId, threadRetry])

  async function loadMoreConversations() {
    if (!conversationResult.nextCursor || conversationResult.loadingMore) return
    const cursor = conversationResult.nextCursor
    const folder = workspace.folder
    const query = appliedConversationQuery.trim()
    const generation = conversationGenerationRef.current
    setConversationResult((current) => ({
      ...current,
      loadingMore: true,
      paginationError: '',
    }))

    try {
      const page = folder === 'inbox' && query
        ? await api.searchInboxConversations({ query, cursor })
        : await api.listConversations({ folder, cursor })
      if (generation !== conversationGenerationRef.current) return
      setConversationResult((current) => ({
        ...current,
        state: 'ready',
        items: mergeConversationPage(current.items, page.conversations),
        nextCursor: page.next_cursor,
        loadingMore: false,
      }))
    } catch {
      if (generation !== conversationGenerationRef.current) return
      setConversationResult((current) => ({
        ...current,
        loadingMore: false,
        paginationError: 'More conversations could not be loaded.',
      }))
    }
  }

  async function loadMoreRecipients() {
    if (!recipientResult.nextCursor || recipientResult.loadingMore) return
    const cursor = recipientResult.nextCursor
    const query = appliedRecipientQuery
    const generation = recipientGenerationRef.current
    setRecipientResult((current) => ({
      ...current,
      loadingMore: true,
      paginationError: '',
    }))

    try {
      const page = await api.searchRecipients({ query, cursor })
      if (generation !== recipientGenerationRef.current) return
      setRecipientResult((current) => ({
        ...current,
        items: mergeRecipientPage(current.items, page.recipients),
        nextCursor: page.next_cursor,
        loadingMore: false,
      }))
    } catch {
      if (generation !== recipientGenerationRef.current) return
      setRecipientResult((current) => ({
        ...current,
        loadingMore: false,
        paginationError: 'More profiles could not be loaded.',
      }))
    }
  }

  async function loadOlderMessages() {
    if (!threadResult.nextBefore || threadResult.loadingOlder) return
    const conversationId = selectedConversationIdRef.current
    if (!conversationId) return
    const before = threadResult.nextBefore
    const generation = threadGenerationRef.current
    setThreadResult((current) => ({
      ...current,
      loadingOlder: true,
      olderPageError: '',
    }))

    try {
      const page = await api.listConversationMessages({
        conversationId,
        before,
      })
      if (
        selectedConversationIdRef.current !== conversationId
        || generation !== threadGenerationRef.current
      ) return
      setThreadResult((current) => ({
        ...current,
        messages: mergeOlderMessages(current.messages, page.messages),
        nextBefore: page.next_before,
        loadingOlder: false,
      }))
    } catch {
      if (
        selectedConversationIdRef.current !== conversationId
        || generation !== threadGenerationRef.current
      ) return
      setThreadResult((current) => ({
        ...current,
        loadingOlder: false,
        olderPageError: 'Older messages could not be loaded.',
      }))
    }
  }

  return {
    workspace,
    conversationQuery,
    appliedConversationQuery,
    conversationResult,
    recipientQuery,
    recipientResult,
    threadResult,
    setConversationQuery,
    setRecipientQuery(value) {
      setRecipientQuery(value)
      if (value.trim() !== appliedRecipientQuery) {
        recipientGenerationRef.current += 1
        setRecipientResult(initialListResult())
      }
    },
    selectFolder(folder) {
      if (!['inbox', 'archive'].includes(folder)) return
      if (folder === workspace.folder) return
      conversationGenerationRef.current += 1
      threadGenerationRef.current += 1
      selectedConversationIdRef.current = null
      setConversationResult(initialListResult('loading'))
      setThreadResult(initialThreadResult())
      dispatch({ type: 'select-folder', folder })
    },
    selectConversation(conversation) {
      selectedConversationIdRef.current = conversation.conversation_id
      threadGenerationRef.current += 1
      setThreadResult(initialThreadResult('loading'))
      dispatch({ type: 'select-conversation', conversation })
    },
    selectRecipient(recipient) {
      selectedConversationIdRef.current = null
      threadGenerationRef.current += 1
      setThreadResult(initialThreadResult())
      dispatch({ type: 'select-recipient', recipient })
    },
    backToList() {
      dispatch({ type: 'back-to-list' })
    },
    submitConversationSearch() {
      const query = conversationQuery.trim()
      conversationGenerationRef.current += 1
      setConversationResult(initialListResult('loading'))
      if (query === appliedConversationQuery) {
        setConversationRetry((current) => current + 1)
      } else {
        setAppliedConversationQuery(query)
      }
    },
    submitRecipientSearch() {
      const query = recipientQuery.trim()
      if (query) {
        recipientGenerationRef.current += 1
        setRecipientResult(initialListResult('loading'))
        if (query === appliedRecipientQuery) {
          setRecipientRetry((current) => current + 1)
        } else {
          setAppliedRecipientQuery(query)
        }
      } else {
        recipientGenerationRef.current += 1
        setAppliedRecipientQuery('')
        setRecipientResult(initialListResult())
      }
    },
    retryConversations() {
      conversationGenerationRef.current += 1
      setConversationResult(initialListResult('loading'))
      setConversationRetry((current) => current + 1)
    },
    retryRecipients() {
      recipientGenerationRef.current += 1
      setRecipientResult(initialListResult('loading'))
      setRecipientRetry((current) => current + 1)
    },
    retryThread() {
      if (!selectedConversationId) return
      threadGenerationRef.current += 1
      setThreadResult(initialThreadResult('loading'))
      setThreadRetry((current) => current + 1)
    },
    loadMoreConversations,
    loadMoreRecipients,
    loadOlderMessages,
  }
}
