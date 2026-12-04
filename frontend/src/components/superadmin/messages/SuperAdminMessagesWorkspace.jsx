import { Archive, ArrowLeft, Inbox, Search } from 'lucide-react'
import { Button } from '../../ui/button.jsx'
import { Input } from '../../ui/input.jsx'

function profileStatus(status) {
  if (status === 'archived') return 'Archived'
  if (status === 'inactive') return 'Inactive'
  if (status === 'active') return 'Active'
  return status
}

function StatusLabel({ status }) {
  return (
    <span className={`messages-status messages-status--${status}`}>
      {profileStatus(status)}
    </span>
  )
}

function EmptyState({ children, className = '' }) {
  return (
    <p className={`messages-empty-state ${className}`.trim()} role="status">
      {children}
    </p>
  )
}

function ErrorState({ children, onRetry }) {
  return (
    <div className="messages-error-state" role="alert">
      <p>{children}</p>
      <Button
        type="button"
        variant="outline"
        className="min-h-11"
        onClick={onRetry}
      >
        Try again
      </Button>
    </div>
  )
}

function SearchForm({
  id,
  label,
  value,
  onChange,
  onSubmit,
  buttonLabel,
}) {
  return (
    <form
      className="messages-search"
      role="search"
      onSubmit={(event) => {
        event.preventDefault()
        onSubmit?.()
      }}
    >
      <label htmlFor={id}>{label}</label>
      <div className="messages-search__controls">
        <Input
          id={id}
          type="search"
          value={value ?? ''}
          onChange={(event) => onChange?.(event.target.value)}
          className="min-h-11"
        />
        <Button
          type="submit"
          variant="outline"
          className="min-h-11 messages-search__submit"
        >
          <Search aria-hidden="true" size={16} />
          <span>{buttonLabel}</span>
        </Button>
      </div>
    </form>
  )
}

function RecipientRow({ recipient, onSelect }) {
  return (
    <li className="messages-recipient-row">
      <button
        type="button"
        className="messages-recipient-row__select"
        onClick={() => onSelect?.(recipient)}
      >
        <span className="messages-row__identity">
          <span className="messages-row__name">{recipient.username}</span>
          <span className="messages-row__role">{recipient.role}</span>
        </span>
        <StatusLabel status={recipient.status} />
      </button>
    </li>
  )
}

export function RecipientSearchContent({
  query = '',
  onQueryChange,
  onSearchSubmit,
  result = { state: 'idle', items: [] },
  onSelectRecipient,
  onRetry,
  onLoadMore,
}) {
  const recipients = result.items ?? []
  const searching = result.state === 'loading' && recipients.length === 0
  const failed = result.state === 'error' && recipients.length === 0

  return (
    <section
      className="messages-recipient-search"
      aria-labelledby="messages-recipient-search-title"
    >
      <h3 id="messages-recipient-search-title">Find a recipient</h3>
      <SearchForm
        id="message-recipient-search"
        label="Search portal profiles"
        value={query}
        onChange={onQueryChange}
        onSubmit={onSearchSubmit}
        buttonLabel="Search"
      />
      {searching ? (
        <p className="messages-state-copy" role="status" aria-busy="true">
          Searching portal profiles
        </p>
      ) : null}
      {failed ? (
        <ErrorState onRetry={onRetry}>
          Profiles are unavailable right now.
        </ErrorState>
      ) : null}
      {result.state === 'ready' && recipients.length === 0 && query.trim() ? (
        <EmptyState>No portal profiles match this search.</EmptyState>
      ) : null}
      {result.state === 'idle' && !query.trim() ? (
        <p className="messages-state-copy">
          Search by username to find a portal profile.
        </p>
      ) : null}
      {recipients.length > 0 ? (
        <ul className="messages-recipient-list">
          {recipients.map((recipient) => (
            <RecipientRow
              key={recipient.id}
              recipient={recipient}
              onSelect={onSelectRecipient}
            />
          ))}
        </ul>
      ) : null}
      {result.paginationError ? (
        <ErrorState onRetry={onLoadMore}>
          More profiles could not be loaded.
        </ErrorState>
      ) : null}
      {result.nextCursor ? (
        <Button
          type="button"
          variant="outline"
          className="min-h-11 messages-load-more"
          disabled={result.loadingMore}
          onClick={onLoadMore}
        >
          {result.loadingMore ? 'Loading more profiles' : 'Load more profiles'}
        </Button>
      ) : null}
    </section>
  )
}

function ConversationRow({ conversation, selected, onSelect }) {
  const recipient = conversation.recipient
  const preview = conversation.last_message?.text

  return (
    <li className="messages-conversation-row">
      <button
        type="button"
        className="messages-conversation-row__select"
        aria-pressed={selected}
        onClick={() => onSelect?.(conversation)}
      >
        <span className="messages-row__identity">
          <span className="messages-row__name">{recipient.username}</span>
          <span className="messages-row__role">{recipient.role}</span>
        </span>
        <StatusLabel status={recipient.status} />
        <span className="messages-conversation-row__preview">
          {preview || 'Open conversation history'}
        </span>
      </button>
    </li>
  )
}

export function ConversationListPane({
  folder = 'inbox',
  onFolderChange,
  headingRef,
  conversationQuery = '',
  appliedConversationQuery = '',
  onConversationQueryChange,
  onConversationSearch,
  conversationResult = { state: 'idle', items: [] },
  selectedConversation,
  onSelectConversation,
  onSelectRecipient,
  recipientQuery = '',
  onRecipientQueryChange,
  onRecipientSearch,
  recipientResult = { state: 'idle', items: [] },
  onRetryConversations,
  onRetryRecipients,
  onLoadMoreConversations,
  onLoadMoreRecipients,
}) {
  const conversations = conversationResult.items ?? []
  const folderName = folder === 'archive' ? 'Archive' : 'Inbox'
  const isLoading = conversationResult.state === 'loading'
    && conversations.length === 0
  const hasError = conversationResult.state === 'error'
    && conversations.length === 0
  const hasSearch = folder === 'inbox' && Boolean(
    (appliedConversationQuery || conversationQuery).trim(),
  )

  return (
    <section className="messages-list-pane" aria-labelledby="messages-list-title">
      <nav className="messages-folder-tabs" aria-label="Message folders">
        <Button
          type="button"
          variant="outline"
          aria-pressed={folder === 'inbox'}
          className={`min-h-11 messages-folder-tab${folder === 'inbox' ? ' messages-folder-tab--selected' : ''}`}
          onClick={() => onFolderChange?.('inbox')}
        >
          <Inbox aria-hidden="true" size={16} />
          Inbox
        </Button>
        <Button
          type="button"
          variant="outline"
          aria-pressed={folder === 'archive'}
          className={`min-h-11 messages-folder-tab${folder === 'archive' ? ' messages-folder-tab--selected' : ''}`}
          onClick={() => onFolderChange?.('archive')}
        >
          <Archive aria-hidden="true" size={16} />
          Archive
        </Button>
      </nav>
      <div className="messages-list-pane__heading">
        <h2 id="messages-list-title" ref={headingRef} tabIndex="-1">
          {folder === 'archive' ? (
            <Archive aria-hidden="true" size={20} />
          ) : (
            <Inbox aria-hidden="true" size={20} />
          )}
          {folderName}
        </h2>
      </div>
      {folder === 'inbox' ? (
        <SearchForm
          id="message-inbox-search"
          label="Search Inbox conversations"
          value={conversationQuery}
          onChange={onConversationQueryChange}
          onSubmit={onConversationSearch}
          buttonLabel="Search"
        />
      ) : null}
      <div className="messages-list-pane__results">
        {isLoading ? (
          <p className="messages-state-copy" role="status" aria-busy="true">
            Loading {folderName} conversations
          </p>
        ) : null}
        {hasError ? (
          <ErrorState onRetry={onRetryConversations}>
            {folderName} conversations are unavailable.
          </ErrorState>
        ) : null}
        {conversationResult.state === 'ready' && conversations.length === 0 ? (
          <EmptyState>
            {hasSearch
              ? 'No Inbox conversations match this search.'
              : `Your ${folderName} is empty.`}
          </EmptyState>
        ) : null}
        {conversations.length > 0 ? (
          <ul className="messages-conversation-list">
            {conversations.map((conversation) => (
              <ConversationRow
                key={conversation.conversation_id}
                conversation={conversation}
                selected={
                  selectedConversation?.conversation_id
                  === conversation.conversation_id
                }
                onSelect={onSelectConversation}
              />
            ))}
          </ul>
        ) : null}
        {conversationResult.paginationError ? (
          <ErrorState onRetry={onLoadMoreConversations}>
            More {folderName.toLowerCase()} conversations could not be loaded.
          </ErrorState>
        ) : null}
        {conversationResult.nextCursor ? (
          <Button
            type="button"
            variant="outline"
            className="min-h-11 messages-load-more"
            disabled={conversationResult.loadingMore}
            onClick={onLoadMoreConversations}
          >
            {conversationResult.loadingMore
              ? 'Loading more conversations'
              : `Load more ${folderName.toLowerCase()} conversations`}
          </Button>
        ) : null}
      </div>
      <RecipientSearchContent
        query={recipientQuery}
        onQueryChange={onRecipientQueryChange}
        onSearchSubmit={onRecipientSearch}
        result={recipientResult}
        onSelectRecipient={onSelectRecipient}
        onRetry={onRetryRecipients}
        onLoadMore={onLoadMoreRecipients}
      />
    </section>
  )
}

function MessageRow({ message, conversation }) {
  const senderName = message.sender_id === conversation.recipient.id
    ? conversation.recipient.username
    : 'Super Admin'
  const timestamp = new Date(message.sent_at)
  const readableTime = Number.isNaN(timestamp.getTime())
    ? message.sent_at
    : timestamp.toLocaleString()

  return (
    <li className="messages-thread__message">
      <div className="messages-thread__message-meta">
        <strong>{senderName}</strong>
        <time dateTime={message.sent_at}>{readableTime}</time>
      </div>
      <p>{message.text}</p>
    </li>
  )
}

export function ConversationThreadPane({
  conversation,
  selectedRecipient = null,
  headingRef,
  result = { state: 'idle', messages: [] },
  onBackToList,
  onRetry,
  onLoadOlder,
}) {
  const messages = result.messages ?? []
  const recipient = conversation?.recipient ?? selectedRecipient
  const title = recipient?.username ?? 'Conversation'
  const loading = result.state === 'loading' && messages.length === 0
  const failed = result.state === 'error' && messages.length === 0

  return (
    <section
      className="messages-thread-pane"
      aria-labelledby="messages-thread-title"
    >
      <header className="messages-thread-pane__header">
        <Button
          type="button"
          variant="outline"
          className="min-h-11 messages-thread-pane__back"
          onClick={onBackToList}
        >
          <ArrowLeft aria-hidden="true" size={16} />
          <span>Conversations</span>
        </Button>
        <div className="messages-thread-pane__identity">
          <h2 id="messages-thread-title" ref={headingRef} tabIndex="-1">
            {title}
          </h2>
          {recipient ? (
            <p>
              {recipient.role}
              <span aria-hidden="true"> · </span>
              {profileStatus(recipient.status)}
            </p>
          ) : null}
        </div>
      </header>
      {conversation ? (
        <div className="messages-thread">
          {result.nextBefore ? (
            <Button
              type="button"
              variant="outline"
              className="min-h-11 messages-load-more"
              disabled={result.loadingOlder}
              onClick={onLoadOlder}
            >
              {result.loadingOlder
                ? 'Loading older messages'
                : 'Load older messages'}
            </Button>
          ) : null}
          {result.olderPageError ? (
            <ErrorState onRetry={onLoadOlder}>
              Older messages could not be loaded.
            </ErrorState>
          ) : null}
          {loading ? (
            <p className="messages-state-copy" role="status" aria-busy="true">
              Loading conversation history
            </p>
          ) : null}
          {failed ? (
            <ErrorState onRetry={onRetry}>
              Conversation history is unavailable.
            </ErrorState>
          ) : null}
          {result.state === 'ready' && messages.length === 0 ? (
            <EmptyState>No messages are available in this conversation.</EmptyState>
          ) : null}
          {messages.length > 0 ? (
            <ol className="messages-thread__history" aria-label="Message history">
              {messages.map((message) => (
                <MessageRow
                  key={message.id}
                  message={message}
                  conversation={conversation}
                />
              ))}
            </ol>
          ) : null}
        </div>
      ) : selectedRecipient ? (
        <div className="messages-thread__not-started" role="status">
          Recipient selected. Open a conversation from Inbox or Archive to view
          its history. Message composition is not available in this view yet.
        </div>
      ) : (
        <div className="messages-thread__placeholder" role="status">
          <h3>Select a conversation</h3>
          <p>Choose an Inbox or Archive conversation to view its history.</p>
        </div>
      )}
    </section>
  )
}
