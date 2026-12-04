import { useEffect, useState } from 'react'
import { ExternalLink, Megaphone, Paperclip } from 'lucide-react'
import { Badge } from '../../components/ui/badge.jsx'
import { Button } from '../../components/ui/button.jsx'
import { Card, CardContent } from '../../components/ui/card.jsx'
import { requestJson } from '../../lib/api.js'
import {
  formatAnnouncementTimestamp,
  formatAttachmentSize,
} from '../../features/shared/announcementPresentation.js'
import './Announcements.css'

const announcementsPath = '/api/announcements'

function csrfToken() {
  return document.querySelector('meta[name="csrf-token"]')?.content ?? ''
}

function AttachmentAccess({ announcementId, attachment }) {
  const [result, setResult] = useState({ state: 'idle' })

  async function prepareLink() {
    setResult({ state: 'loading' })
    try {
      const response = await requestJson(
        `${announcementsPath}/${announcementId}/attachments/${attachment.id}`,
      )
      if (typeof response?.data?.url !== 'string') {
        throw new Error('The file is unavailable right now.')
      }
      setResult({ state: 'ready', url: response.data.url })
    } catch {
      setResult({ state: 'error' })
    }
  }

  return (
    <li className="announcement-attachment">
      <Paperclip aria-hidden="true" size={16} />
      <span className="announcement-attachment__name">
        {attachment.filename}
      </span>
      <span className="announcement-attachment__size">
        {formatAttachmentSize(attachment.size_bytes)}
      </span>
      {result.state === 'ready' ? (
        <a
          className="announcement-attachment__open"
          href={result.url}
          target="_blank"
          rel="noopener noreferrer"
        >
          Open file
          <ExternalLink aria-hidden="true" size={16} />
        </a>
      ) : (
        <Button
          type="button"
          variant="outline"
          className="min-h-11 announcement-attachment__button"
          disabled={result.state === 'loading'}
          onClick={prepareLink}
        >
          {result.state === 'loading' ? 'Preparing link…' : 'Get file link'}
        </Button>
      )}
      {result.state === 'error' && (
        <span className="announcement-attachment__error" role="alert">
          The file is unavailable right now.
        </span>
      )}
    </li>
  )
}

function AnnouncementCard({ announcement, onRead }) {
  const [readState, setReadState] = useState('idle')
  const isUnread = announcement.is_read === false

  async function markAsRead() {
    setReadState('sending')
    try {
      await requestJson(`${announcementsPath}/${announcement.id}/read`, {
        method: 'POST',
        body: new URLSearchParams({ csrf_token: csrfToken() }),
      })
      setReadState('success')
      onRead(announcement.id)
    } catch {
      setReadState('error')
    }
  }

  return (
    <article
      className={`announcement-card${isUnread ? ' announcement-card--unread' : ''}`}
      aria-labelledby={`announcement-title-${announcement.id}`}
    >
      <Card className="announcement-card__surface">
        <CardContent className="announcement-card__content">
          <header className="announcement-card__header">
            <div className="announcement-card__title-group">
              <h2 id={`announcement-title-${announcement.id}`}>
                {announcement.title}
              </h2>
              {isUnread ? (
                <Badge
                  variant="outline"
                  className="announcement-status announcement-status--info"
                >
                  Unread
                </Badge>
              ) : (
                <Badge
                  variant="outline"
                  className="announcement-status announcement-status--neutral"
                >
                  Read
                </Badge>
              )}
            </div>
            <time
              className="announcement-card__published"
              dateTime={announcement.published_at}
            >
              Published {formatAnnouncementTimestamp(announcement.published_at)}
            </time>
          </header>

          <p className="announcement-card__body">{announcement.body}</p>

          {announcement.attachments?.length > 0 && (
            <section
              className="announcement-card__attachments"
              aria-label={`Attachments for ${announcement.title}`}
            >
              <h3>Attachments</h3>
              <ul>
                {announcement.attachments.map((attachment) => (
                  <AttachmentAccess
                    key={attachment.id}
                    announcementId={announcement.id}
                    attachment={attachment}
                  />
                ))}
              </ul>
            </section>
          )}

          {isUnread && (
            <div className="announcement-card__actions">
              <Button
                type="button"
                variant="outline"
                className="min-h-11"
                disabled={readState === 'sending'}
                onClick={markAsRead}
              >
                {readState === 'sending' ? 'Marking read…' : 'Mark as read'}
              </Button>
              {readState === 'error' && (
                <p className="announcement-card__error" role="alert">
                  Couldn’t mark this announcement as read.
                </p>
              )}
            </div>
          )}
        </CardContent>
      </Card>
    </article>
  )
}

export default function Announcements() {
  const [result, setResult] = useState({
    state: 'loading',
    announcements: [],
    nextCursor: null,
  })
  const [loadingMore, setLoadingMore] = useState(false)
  const [paginationError, setPaginationError] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    const parameters = new URLSearchParams({ limit: '20' })
    requestJson(`${announcementsPath}?${parameters}`, {
      signal: controller.signal,
    })
      .then((response) => {
        const data = response?.data
        if (!Array.isArray(data?.announcements)) {
          throw new Error('The announcements response is invalid.')
        }
        setResult({
          state: 'ready',
          announcements: data.announcements,
          nextCursor: data.next_cursor ?? null,
        })
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setResult({
            state: 'error',
            announcements: [],
            nextCursor: null,
          })
        }
      })
    return () => controller.abort()
  }, [])

  async function loadMore() {
    if (!result.nextCursor || loadingMore) return
    setLoadingMore(true)
    setPaginationError('')
    const parameters = new URLSearchParams({
      cursor: result.nextCursor,
      limit: '20',
    })
    try {
      const response = await requestJson(`${announcementsPath}?${parameters}`)
      const data = response?.data
      if (!Array.isArray(data?.announcements)) {
        throw new Error('The announcements response is invalid.')
      }
      setResult((current) => ({
        ...current,
        announcements: [...current.announcements, ...data.announcements],
        nextCursor: data.next_cursor ?? null,
      }))
    } catch {
      setPaginationError('More announcements are unavailable right now.')
    } finally {
      setLoadingMore(false)
    }
  }

  function markRead(announcementId) {
    setResult((current) => ({
      ...current,
      announcements: current.announcements.map((announcement) => (
        announcement.id === announcementId
          ? { ...announcement, is_read: true }
          : announcement
      )),
    }))
    window.dispatchEvent(new Event('icare:announcements-changed'))
  }

  return (
    <section
      className="announcements-page announcements-page--audience"
      aria-labelledby="announcements-title"
    >
      <header className="announcements-page__header">
        <div className="announcements-page__heading">
          <div className="announcements-page__title">
            <Megaphone aria-hidden="true" size={24} />
            <h1 id="announcements-title">Announcements</h1>
          </div>
          <p>Updates from your daycare.</p>
        </div>
      </header>

      {result.state === 'loading' && (
        <Card className="announcement-state">
          <CardContent role="status">Loading published announcements</CardContent>
        </Card>
      )}
      {result.state === 'error' && (
        <p className="announcement-state announcement-state--error" role="alert">
          Published announcements are unavailable right now.
        </p>
      )}
      {result.state === 'ready' && result.announcements.length === 0 && (
        <Card className="announcement-empty">
          <CardContent>
            <h2>No published announcements</h2>
            <p>New updates will appear here when they’re published.</p>
          </CardContent>
        </Card>
      )}
      {result.state === 'ready' && result.announcements.length > 0 && (
        <div className="announcement-list" aria-label="Published announcements">
          {result.announcements.map((announcement) => (
            <AnnouncementCard
              key={announcement.id}
              announcement={announcement}
              onRead={markRead}
            />
          ))}
        </div>
      )}

      {paginationError && (
        <p className="announcement-state announcement-state--error" role="alert">
          {paginationError}
        </p>
      )}
      {result.state === 'ready' && result.nextCursor && (
        <Button
          type="button"
          variant="outline"
          className="min-h-11 announcement-load-more"
          disabled={loadingMore}
          onClick={loadMore}
        >
          {loadingMore ? 'Loading more…' : 'Load more announcements'}
        </Button>
      )}
    </section>
  )
}
