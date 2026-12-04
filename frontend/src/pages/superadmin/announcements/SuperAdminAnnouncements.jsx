import { useEffect, useState } from 'react'
import { Archive, Megaphone, Plus } from 'lucide-react'
import { AnnouncementEditor } from '../../../components/superadmin/announcements/AnnouncementEditor.jsx'
import { Badge } from '../../../components/ui/badge.jsx'
import { Button } from '../../../components/ui/button.jsx'
import { Card, CardContent } from '../../../components/ui/card.jsx'
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '../../../components/ui/dialog.jsx'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '../../../components/ui/select.jsx'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '../../../components/ui/table.jsx'
import { requestJson } from '../../../lib/api.js'
import { formatAnnouncementTimestamp } from '../../../features/shared/announcementPresentation.js'
import { ANNOUNCEMENT_STATUS_FILTERS } from '../../../features/superadmin/announcements/announcementFormRules.js'
import { toast } from '../../../components/ui/toast.jsx'
import { retentionFeedback } from '../../../features/superadmin/settings/retentionFeedback.js'
import '../../shared/Announcements.css'

const feedback = retentionFeedback(toast, 'announcement-feedback')

const managementPath = '/api/superadmin/announcements'

function readCsrfToken() {
  return document.querySelector('meta[name="csrf-token"]')?.content ?? ''
}

function statusLabel(status) {
  return status.charAt(0).toUpperCase() + status.slice(1)
}

function statusClass(status) {
  if (status === 'published') return 'announcement-status--success'
  if (status === 'scheduled') return 'announcement-status--info'
  if (status === 'expired') return 'announcement-status--warning'
  return 'announcement-status--neutral'
}

function dateDetails(announcement) {
  if (announcement.status === 'scheduled' && announcement.scheduled_at) {
    return ['Scheduled', announcement.scheduled_at]
  }
  if (announcement.published_at) {
    return ['Published', announcement.published_at]
  }
  return ['Created', announcement.created_at]
}

function ArchiveAnnouncement({ announcement, onArchived }) {
  const [open, setOpen] = useState(false)
  const [state, setState] = useState('idle')
  const [error, setError] = useState('')

  async function archive() {
    if (state === 'sending') return
    setState('sending')
    setError('')
    try {
      await requestJson(
        `${managementPath}/${announcement.id}/archive`,
        {
          method: 'POST',
          body: new URLSearchParams({ csrf_token: readCsrfToken() }),
        },
      )
      setOpen(false)
      setState('idle')
      onArchived()
    } catch {
      setState('error')
      setError('This announcement could not be archived.')
    }
  }

  return (
    <Dialog open={open} onOpenChange={(next) => {
      if (state !== 'sending') setOpen(next)
    }}>
      <DialogTrigger render={
        <Button
          type="button"
          variant="outline"
          className="min-h-11 announcement-row__archive"
        />
      }>
        <Archive aria-hidden="true" size={16} />
        Archive
      </DialogTrigger>
      <DialogContent className="announcement-archive-dialog motion-reduce:animate-none motion-reduce:transition-none">
        <DialogHeader>
          <DialogTitle>Archive this announcement?</DialogTitle>
          <DialogDescription>
            “{announcement.title}” will no longer appear to readers. It will
            remain in Super Admin history.
          </DialogDescription>
        </DialogHeader>
        {error && <p className="announcement-editor__error" role="alert">{error}</p>}
        <DialogFooter>
          <DialogClose render={
            <Button
              type="button"
              variant="outline"
              className="min-h-11"
              disabled={state === 'sending'}
            />
          }>Cancel</DialogClose>
          <Button
            type="button"
            variant="destructive"
            className="min-h-11 announcement-archive-confirm"
            disabled={state === 'sending'}
            onClick={archive}
          >
            {state === 'sending' ? 'Archiving…' : 'Archive announcement'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function ManagementTable({ announcements, onEdit, onArchived }) {
  return (
    <Card className="announcement-management-list">
      <CardContent className="p-0">
        <Table
          className="announcement-management-table"
          aria-label="Announcement history"
          containerProps={{
            className: 'announcement-management-table-region',
            tabIndex: 0,
            role: 'region',
            'aria-label': 'Announcement history. Scroll horizontally to see all columns.',
          }}
        >
          <TableHeader>
            <TableRow>
              <TableHead scope="col" className="text-left">Announcement</TableHead>
              <TableHead scope="col" className="text-left">Status</TableHead>
              <TableHead scope="col" className="text-left">Timing</TableHead>
              <TableHead scope="col" className="text-left">Files</TableHead>
              <TableHead scope="col" className="text-right">Actions</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {announcements.map((announcement) => {
              const [dateLabel, dateValue] = dateDetails(announcement)
              const canEdit = announcement.can_edit
                && !['expired', 'archived'].includes(announcement.status)
              const canArchive = announcement.can_edit
                && announcement.status === 'published'
              return (
                <TableRow key={announcement.id}>
                  <TableCell className="announcement-row__content text-left">
                    <strong>{announcement.title}</strong>
                    <p>{announcement.body}</p>
                  </TableCell>
                  <TableCell className="text-left">
                    <Badge
                      variant="outline"
                      className={`announcement-status ${statusClass(announcement.status)}`}
                    >
                      {statusLabel(announcement.status)}
                    </Badge>
                  </TableCell>
                  <TableCell className="announcement-row__timing text-left">
                    <span>{dateLabel}</span>
                    <time dateTime={dateValue}>
                      {formatAnnouncementTimestamp(dateValue)}
                    </time>
                    {announcement.expires_at && (
                      <span className="announcement-row__expiration">
                        Expires {formatAnnouncementTimestamp(announcement.expires_at)}
                      </span>
                    )}
                  </TableCell>
                  <TableCell className="text-left">
                    {announcement.attachments?.length
                      ? `${announcement.attachments.length} ${announcement.attachments.length === 1 ? 'file' : 'files'}`
                      : 'None'}
                  </TableCell>
                  <TableCell className="announcement-row__actions text-right">
                    <div className="announcement-row__action-buttons">
                      {canEdit && (
                        <Button
                          type="button"
                          variant="outline"
                          className="min-h-11"
                          aria-label={`Edit ${announcement.title}`}
                          onClick={() => onEdit(announcement)}
                        >
                          Edit
                        </Button>
                      )}
                      {canArchive && (
                        <ArchiveAnnouncement
                          announcement={announcement}
                          onArchived={onArchived}
                        />
                      )}
                      {!canEdit && !canArchive && (
                        <span className="announcement-row__unavailable">
                          History only
                        </span>
                      )}
                    </div>
                  </TableCell>
                </TableRow>
              )
            })}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  )
}

export default function SuperAdminAnnouncements() {
  const [status, setStatus] = useState('all')
  const [result, setResult] = useState({
    requestKey: null,
    state: 'loading',
    announcements: [],
    nextCursor: null,
  })
  const [revision, setRevision] = useState(0)
  const [editor, setEditor] = useState(null)
  const [loadingMore, setLoadingMore] = useState(false)
  const [paginationError, setPaginationError] = useState('')
  const requestKey = `${status}:${revision}`

  useEffect(() => {
    const controller = new AbortController()
    const parameters = new URLSearchParams({ limit: '20' })
    if (status !== 'all') parameters.set('status', status)

    requestJson(`${managementPath}?${parameters}`, {
      signal: controller.signal,
    })
      .then((response) => {
        const data = response?.data
        if (!Array.isArray(data?.announcements)) {
          throw new Error('The announcements response is invalid.')
        }
        setResult({
          requestKey,
          state: 'ready',
          announcements: data.announcements,
          nextCursor: data.next_cursor ?? null,
        })
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setResult({
            requestKey,
            state: 'error',
            announcements: [],
            nextCursor: null,
          })
        }
      })
    return () => controller.abort()
  }, [requestKey, status])

  const visibleResult = result.requestKey === requestKey
    ? result
    : { state: 'loading', announcements: [], nextCursor: null }

  async function loadMore() {
    if (!visibleResult.nextCursor || loadingMore) return
    setLoadingMore(true)
    setPaginationError('')
    const parameters = new URLSearchParams({
      cursor: visibleResult.nextCursor,
      limit: '20',
    })
    if (status !== 'all') parameters.set('status', status)
    try {
      const response = await requestJson(`${managementPath}?${parameters}`)
      const data = response?.data
      if (!Array.isArray(data?.announcements)) {
        throw new Error('The announcements response is invalid.')
      }
      setResult((current) => current.requestKey !== requestKey
        ? current
        : {
          ...current,
          announcements: [...current.announcements, ...data.announcements],
          nextCursor: data.next_cursor ?? null,
        })
    } catch {
      setPaginationError('More announcements are unavailable right now.')
    } finally {
      setLoadingMore(false)
    }
  }

  function savedAnnouncement() {
    feedback.success(editor?.announcement
      ? 'Announcement changes saved.'
      : 'Announcement saved.')
    setEditor(null)
    setRevision((current) => current + 1)
    window.dispatchEvent(new Event('icare:announcements-changed'))
  }

  function archivedAnnouncement() {
    feedback.success('Announcement archived. It remains in history.')
    setRevision((current) => current + 1)
    window.dispatchEvent(new Event('icare:announcements-changed'))
  }

  return (
    <section
      className="announcements-page announcements-page--management"
      aria-labelledby="announcements-title"
    >
      <header className="announcements-page__header">
        <div className="announcements-page__heading">
          <div className="announcements-page__title">
            <Megaphone aria-hidden="true" size={24} />
            <h1 id="announcements-title">Announcements</h1>
          </div>
          <p>Create updates for all active roles and review their status.</p>
        </div>
        <Button
          type="button"
          className="min-h-11 announcement-new-button announcement-primary-action"
          aria-expanded={Boolean(editor)}
          onClick={() => {
            setEditor(editor ? null : { announcement: null })
          }}
        >
          <Plus aria-hidden="true" size={20} />
          {editor ? 'Close form' : 'New announcement'}
        </Button>
      </header>

      {editor && (
        <AnnouncementEditor
          key={editor.announcement?.id ?? 'new-announcement'}
          announcement={editor.announcement}
          onCancel={() => setEditor(null)}
          onSaved={savedAnnouncement}
        />
      )}

      <div className="announcement-management-toolbar">
        <div>
          <h2>Announcement history</h2>
          <p>Review status, timing, attachments, and available actions.</p>
        </div>
      <div className="announcement-management-filter">
          <label htmlFor="announcement-status-filter">Status</label>
          <Select value={status} onValueChange={(value) => {
            setStatus(value)
            setPaginationError('')
          }}>
            <SelectTrigger
              id="announcement-status-filter"
              className="announcement-management-filter__select"
              aria-label="Filter announcements by status"
            >
              <SelectValue>
              {ANNOUNCEMENT_STATUS_FILTERS.find(([value]) => value === status)?.[1]
                ?? 'All statuses'}
              </SelectValue>
            </SelectTrigger>
            <SelectContent className="announcement-management-filter__content">
              {ANNOUNCEMENT_STATUS_FILTERS.map(([value, label]) => (
                <SelectItem key={value} value={value}>{label}</SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </div>

      {visibleResult.state === 'loading' && (
        <Card className="announcement-state">
          <CardContent role="status">Loading announcements</CardContent>
        </Card>
      )}
      {visibleResult.state === 'error' && (
        <p className="announcement-state announcement-state--error" role="alert">
          Announcement history is unavailable right now.
        </p>
      )}
      {visibleResult.state === 'ready' && visibleResult.announcements.length === 0 && (
        <Card className="announcement-empty">
          <CardContent>
            <h2>
              {status === 'all'
                ? 'No announcements yet'
                : `No ${statusLabel(status).toLowerCase()} announcements`}
            </h2>
            <p>
              {status === 'all'
                ? 'Create a draft, schedule an update, or publish one now.'
                : 'Choose another status to see more announcement history.'}
            </p>
          </CardContent>
        </Card>
      )}
      {visibleResult.state === 'ready' && visibleResult.announcements.length > 0 && (
        <ManagementTable
          announcements={visibleResult.announcements}
          onEdit={(announcement) => {
            setEditor({ announcement })
          }}
          onArchived={archivedAnnouncement}
        />
      )}

      {paginationError && (
        <p className="announcement-state--error" role="alert">
          {paginationError}
        </p>
      )}
      {visibleResult.state === 'ready' && visibleResult.nextCursor && (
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
