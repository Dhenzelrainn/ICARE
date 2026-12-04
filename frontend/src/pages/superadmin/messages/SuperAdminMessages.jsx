import { useEffect, useRef } from 'react'
import {
  ConversationListPane,
  ConversationThreadPane,
} from '../../../components/superadmin/messages/SuperAdminMessagesWorkspace.jsx'
import { useSuperAdminMessagesWorkspace } from '../../../features/superadmin/messages/useSuperAdminMessagesWorkspace.js'
import './SuperAdminMessages.css'

export default function SuperAdminMessages() {
  const messages = useSuperAdminMessagesWorkspace()
  const listHeadingRef = useRef(null)
  const threadHeadingRef = useRef(null)
  const previousPane = useRef(messages.workspace.mobilePane)

  useEffect(() => {
    if (previousPane.current === messages.workspace.mobilePane) return
    previousPane.current = messages.workspace.mobilePane
    const heading = messages.workspace.mobilePane === 'thread'
      ? threadHeadingRef.current
      : listHeadingRef.current
    heading?.focus({ preventScroll: true })
  }, [messages.workspace.mobilePane])

  return (
    <section
      className="superadmin-messages"
      aria-labelledby="superadmin-messages-title"
      data-mobile-pane={messages.workspace.mobilePane}
    >
      <header className="page-header portal-page-heading superadmin-messages__heading">
        <div>
          <h1 id="superadmin-messages-title">Messages</h1>
          <p>Search portal profiles or choose a conversation to view its history.</p>
        </div>
      </header>
      <div className="messages-workspace">
        <ConversationListPane
          folder={messages.workspace.folder}
          onFolderChange={messages.selectFolder}
          headingRef={listHeadingRef}
          conversationQuery={messages.conversationQuery}
          appliedConversationQuery={messages.appliedConversationQuery}
          onConversationQueryChange={messages.setConversationQuery}
          onConversationSearch={messages.submitConversationSearch}
          conversationResult={messages.conversationResult}
          selectedConversation={messages.workspace.selectedConversation}
          onSelectConversation={messages.selectConversation}
          recipientQuery={messages.recipientQuery}
          onRecipientQueryChange={messages.setRecipientQuery}
          onRecipientSearch={messages.submitRecipientSearch}
          recipientResult={messages.recipientResult}
          onSelectRecipient={messages.selectRecipient}
          onRetryConversations={messages.retryConversations}
          onRetryRecipients={messages.retryRecipients}
          onLoadMoreConversations={messages.loadMoreConversations}
          onLoadMoreRecipients={messages.loadMoreRecipients}
        />
        <ConversationThreadPane
          conversation={messages.workspace.selectedConversation}
          selectedRecipient={messages.workspace.selectedRecipient}
          headingRef={threadHeadingRef}
          result={messages.threadResult}
          onBackToList={messages.backToList}
          onRetry={messages.retryThread}
          onLoadOlder={messages.loadOlderMessages}
        />
      </div>
    </section>
  )
}
