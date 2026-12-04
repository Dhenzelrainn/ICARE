import { useEffect, useState } from 'react'
import { Button } from '../../../components/ui/button'
import { Card, CardContent } from '../../../components/ui/card'
import {
  Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter,
  DialogHeader, DialogTitle, DialogTrigger,
} from '../../../components/ui/dialog'
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from '../../../components/ui/select'
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from '../../../components/ui/table'
import {
  filterActivityEvents,
  getActivityDetailsPath,
} from '../../../features/superadmin/activity-log/activityLog.js'
import { formatMaintenanceWindow } from '../../../features/superadmin/settings/maintenanceMode.js'
import { formatPrivacyNotice } from '../../../features/shared/privacyNotice.js'
import { formatSecurityPolicy } from '../../../features/superadmin/settings/securityPolicy.js'
import { toast } from '../../../components/ui/toast.jsx'
import { retentionFeedback } from '../../../features/superadmin/settings/retentionFeedback.js'
import './SuperAdminActivityLog.css'

const feedback = retentionFeedback(toast, 'activity-log-feedback')

const activityPath = '/api/superadmin/activity'
const activityPageSize = 25
const eventNames = {
  'session.login': 'Logged in',
  'session.logout': 'Logged out',
  'session.revoked': 'Ended a session',
}
const logoutReasonNames = {
  manual_logout: 'Manual logout',
  inactivity_timeout: 'Inactivity timeout',
  session_expired: 'Session expired',
  forced_logout: 'Forced logout',
  unknown: 'Unknown',
}
const timestamp = new Intl.DateTimeFormat(undefined, {
  year: 'numeric', month: 'short', day: 'numeric',
  hour: 'numeric', minute: '2-digit', second: '2-digit', timeZoneName: 'short',
})

async function readActivity(path, options) {
  const response = await fetch(path, { ...options, credentials: 'same-origin' })
  const payload = await response.json()
  if (!response.ok) throw new Error(payload.error)
  return payload.data
}

function roleName(role) {
  if (role === 'SuperAdmin') return 'Super Admin'
  return role || 'Unavailable'
}

function detailRows(data) {
  if (data.source === 'settings') {
    const pendingEffectiveAt = data.after_value?.pending_effective_at
    const formatValue = {
      'security.session_policy': formatSecurityPolicy,
      'operations.maintenance_window': formatMaintenanceWindow,
      'operations.privacy_notice': formatPrivacyNotice,
    }[data.setting_key] ?? formatRetentionPolicy
    return [
      ['Activity', 'Settings change'],
      ['Setting', data.setting_label],
      ['Performed by', `${data.actor_name} (${roleName(data.actor_role)})`],
      [
        'Date and time',
        data.occurred_at ? timestamp.format(new Date(data.occurred_at)) : null,
      ],
      ['Before', formatValue(data.before_value)],
      ['After', formatValue(data.after_value)],
      [
        'Effective date',
        timestamp.format(new Date(pendingEffectiveAt || data.occurred_at)),
      ],
    ]
  }

  const accountName = data.session_user_name || data.target_name || data.actor_name
  const accountRole = data.session_user_role
    || (data.kind === 'session.login' ? data.actor_role : null)
  const rows = [
    ['Activity', eventNames[data.kind] || 'Unavailable'],
    ['Account', accountName],
    ['Role', roleName(accountRole)],
  ]

  if (data.actor_name && data.actor_name !== accountName) {
    rows.push(['Performed by', `${data.actor_name} (${roleName(data.actor_role)})`])
  }
  rows.push([
    'Date and time',
    data.occurred_at ? timestamp.format(new Date(data.occurred_at)) : null,
  ])

  if (data.kind !== 'session.login') {
    rows.push([
      'Logout reason',
      logoutReasonNames[data.logout_reason] || 'Unknown',
    ])
    if (data.login_occurred_at) {
      rows.push([
        'Signed in at',
        timestamp.format(new Date(data.login_occurred_at)),
      ])
    }
  }

  rows.push(
    ['IP address', data.ip_address],
    ['Browser', data.browser],
    ['Device / platform', data.device],
    ['Operating system', null],
    ['Sign-in channel', null],
    ['Severity', null],
    ['Location', data.location],
  )
  return rows
}

function formatRetentionPolicy(value) {
  if (!value || typeof value !== 'object') return 'Unavailable'
  const parts = []
  if (Number.isInteger(value.active_days)) {
    parts.push(`Active: ${value.active_days} days`)
  }
  if (Number.isInteger(value.pending_days)) {
    parts.push(`Pending: ${value.pending_days} days`)
  } else if ('pending_days' in value) {
    parts.push('No pending period')
  }
  if (value.pending_effective_at) {
    parts.push(
      `Scheduled for ${timestamp.format(new Date(value.pending_effective_at))}`,
    )
  }
  return parts.length > 0 ? parts.join('; ') : 'Unavailable'
}

function ActivityDetails({ event, onRevoke }) {
  const [open, setOpen] = useState(false)
  const [result, setResult] = useState({ state: 'loading' })
  const [revokeStatus, setRevokeStatus] = useState('idle')
  const detailsPath = getActivityDetailsPath(event)

  useEffect(() => {
    if (!open) return undefined
    const controller = new AbortController()
    readActivity(detailsPath, { signal: controller.signal })
      .then((data) => setResult({ state: 'ready', data }))
      .catch(() => {
        if (!controller.signal.aborted) setResult({ state: 'unavailable' })
      })
    return () => controller.abort()
  }, [open, detailsPath])

  async function revokeSession() {
    if (revokeStatus === 'sending') return
    setRevokeStatus('sending')
    try {
      const csrf = document.querySelector('meta[name="csrf-token"]')?.content
      await readActivity(`${activityPath}/${event.id}/revoke`, {
        method: 'POST',
        body: new URLSearchParams({ csrf_token: csrf ?? '' }),
      })
      setRevokeStatus('success')
      setOpen(false)
      feedback.success('Session ended. Other sessions are unchanged.')
      onRevoke()
    } catch {
      setRevokeStatus('error')
    }
  }

  return (
    <Dialog open={open} onOpenChange={(next) => {
      if (!next && revokeStatus === 'sending') return
      if (next) {
        setResult({ state: 'loading' })
        setRevokeStatus('idle')
      }
      setOpen(next)
    }}>
      <DialogTrigger render={
        <Button
          variant="default"
          className="min-h-11 cursor-pointer activity-log-view-button"
          aria-label={`View activity details for ${event.target_name || event.actor_name}`}
        />
      }>View</DialogTrigger>
      <DialogContent showCloseButton={false}
        className="activity-log-details-dialog motion-reduce:animate-none">
        <DialogHeader>
          <DialogTitle>
            {event.source === 'settings'
              ? 'Settings change details'
              : event.kind === 'session.login' ? 'Login details' : 'Session details'}
          </DialogTitle>
          <DialogDescription className="activity-log-details-description">
            {event.source === 'settings'
              ? event.summary
              : `${eventNames[event.kind]} · ${timestamp.format(new Date(event.occurred_at))}`}
          </DialogDescription>
        </DialogHeader>
        {result.state === 'loading' && <p role="status">Loading activity details…</p>}
        {result.state === 'unavailable' && <p role="alert">Activity details are unavailable.</p>}
        {result.state === 'ready' && (
          <dl className="activity-log-details-grid">
            {detailRows(result.data).map(([label, value]) => (
              <div key={label} className="activity-log-details-row">
                <dt>{label}</dt>
                <dd>{value || 'Unavailable'}</dd>
              </div>
            ))}
          </dl>
        )}
        {result.state === 'ready'
          && event.source === 'session'
          && event.kind === 'session.login'
          && event.can_revoke
          && revokeStatus === 'idle' && (
          <Button
            type="button"
            variant="destructive"
            className="min-h-11 w-full cursor-pointer sm:w-auto"
            onClick={() => setRevokeStatus('confirming')}
          >
            Log out session
          </Button>
        )}
        {['confirming', 'sending', 'error'].includes(revokeStatus) && (
          <div className="space-y-3" role="group" aria-label="Confirm session logout">
            <p id={`activity-revoke-description-${event.id}`} className="m-0">
              Log out {event.actor_name}’s session? Their other sessions won’t be affected.
            </p>
            {revokeStatus === 'error' && (
              <p role="alert" className="m-0">
                Couldn’t end this session. It may already be inactive.
              </p>
            )}
            <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
              <Button
                type="button"
                variant="outline"
                className="min-h-11 w-full cursor-pointer sm:w-auto"
                disabled={revokeStatus === 'sending'}
                onClick={() => setRevokeStatus('idle')}
              >
                Cancel
              </Button>
              <Button
                type="button"
                variant="destructive"
                className="min-h-11 w-full cursor-pointer sm:w-auto"
                aria-describedby={`activity-revoke-description-${event.id}`}
                disabled={revokeStatus === 'sending'}
                onClick={revokeSession}
              >
                {revokeStatus === 'sending'
                  ? 'Logging out…'
                  : revokeStatus === 'error' ? 'Try again' : 'Log out session'}
              </Button>
            </div>
          </div>
        )}
        <DialogFooter className="activity-log-dialog-footer p-3">
          <DialogClose render={
            <Button
              variant="default"
              className="min-h-11 cursor-pointer"
              disabled={revokeStatus === 'sending'}
            />
          }>Close</DialogClose>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

export default function SuperAdminActivityLog() {
  const [result, setResult] = useState({
    state: 'loading',
    events: [],
    nextCursor: null,
  })
  const [revision, setRevision] = useState(0)
  const [roleFilter, setRoleFilter] = useState('all')
  const [loadingMore, setLoadingMore] = useState(false)
  const [pageError, setPageError] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    readActivity(`${activityPath}?limit=${activityPageSize}`, {
      signal: controller.signal,
    })
      .then((data) => {
        if (!Array.isArray(data?.events)) {
          throw new Error('The activity page is invalid.')
        }
        setResult({
          state: 'ready',
          events: data.events,
          nextCursor: data.next_cursor || null,
        })
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setResult({
            state: 'unavailable',
            events: [],
            nextCursor: null,
          })
        }
      })
    return () => controller.abort()
  }, [revision])

  async function loadOlderActivity() {
    if (!result.nextCursor || loadingMore) return
    setLoadingMore(true)
    setPageError(false)
    const query = new URLSearchParams({
      limit: String(activityPageSize),
      cursor: result.nextCursor,
    })
    try {
      const data = await readActivity(`${activityPath}?${query}`)
      if (!Array.isArray(data?.events)) {
        throw new Error('The activity page is invalid.')
      }
      setResult((current) => ({
        ...current,
        events: [...current.events, ...data.events],
        nextCursor: data.next_cursor || null,
      }))
    } catch {
      setPageError(true)
    } finally {
      setLoadingMore(false)
    }
  }

  function onRevoke(eventId) {
    setResult((value) => ({
      ...value,
      events: value.events.map((event) => (
        event.source === 'session' && event.id === eventId
        ? { ...event, can_revoke: false }
        : event
      )),
    }))
    setRevision((value) => value + 1)
  }

  const filteredEvents = filterActivityEvents(result.events, roleFilter)

  return (
    <section className="min-w-0 space-y-6" aria-labelledby="activity-title">
      <header>
        <h1 id="activity-title">Activity log</h1>
        <p className="m-0 max-w-prose text-[var(--color-text)]">
          Review sign-ins, session activity, and Settings changes. Session
          history is retained for 30 days. Settings history follows its own
          retention period.
        </p>
      </header>
      <Card className="min-w-0 gap-0 border-[var(--color-border)] bg-[var(--color-canvas)] py-0 shadow-none">
        <CardContent className="min-w-0 p-0">
          {result.state === 'loading' && <p role="status" className="m-0 p-4">Loading activity…</p>}
          {result.state === 'unavailable' && (
            <div className="flex flex-wrap items-center gap-3 p-4">
              <p role="alert" className="m-0">Activity is unavailable right now.</p>
              <Button type="button" className="min-h-11 cursor-pointer" onClick={() => {
                setResult({
                  state: 'loading',
                  events: [],
                  nextCursor: null,
                })
                setRevision((value) => value + 1)
              }}>Try again</Button>
            </div>
          )}
          {result.state === 'ready' && result.events.length === 0 && (
            <p className="m-0 p-4">
              No activity recorded yet. New sign-ins or Settings changes will
              appear here.
            </p>
          )}
          {result.events.length > 0 && (
            <>
              <div className="activity-log-filter">
                <label htmlFor="activity-role-filter" className="font-medium">
                  Filter by role
                </label>
                <Select value={roleFilter} onValueChange={setRoleFilter}>
                  <SelectTrigger
                    id="activity-role-filter"
                    className="min-h-11 w-full cursor-pointer sm:w-52"
                    aria-label="Filter activity by role"
                  >
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="all">All roles</SelectItem>
                    <SelectItem value="Admin">Admin</SelectItem>
                    <SelectItem value="Teacher">Teacher</SelectItem>
                    <SelectItem value="Student">Students</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              {filteredEvents.length === 0 ? (
                <p role="status" className="m-0 p-4">
                  No activity for this role.
                </p>
              ) : (
                <Table className="activity-log-table" aria-label="Recent activity" containerProps={{
                  tabIndex: 0, role: 'region', 'aria-label': 'Activity records. Scroll horizontally to see all columns.',
                }}>
                  <TableHeader className="bg-[var(--color-surface)]">
                    <TableRow>
                      <TableHead scope="col" className="text-left">Account</TableHead>
                      <TableHead scope="col" className="text-left">Activity</TableHead>
                      <TableHead scope="col" className="text-left">Date and time</TableHead>
                      <TableHead scope="col" className="activity-log-actions-head text-right">Actions</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {filteredEvents.map((event) => (
                      <TableRow key={`${event.source}:${event.id}`}>
                        <TableCell className="py-2 text-left [overflow-wrap:anywhere]">
                          <div className="font-semibold">{event.actor_name}</div>
                          <div className="text-[var(--color-muted)]">{roleName(event.actor_role)}</div>
                        </TableCell>
                        <TableCell className="text-left">
                          {event.source === 'settings'
                            ? event.summary
                            : <>
                              {eventNames[event.kind]}
                              {event.kind === 'session.revoked'
                                && event.target_name
                                && ` for ${event.target_name}`}
                            </>}
                        </TableCell>
                        <TableCell className="text-left">
                          <time dateTime={event.occurred_at}>{timestamp.format(new Date(event.occurred_at))}</time>
                        </TableCell>
                        <TableCell className="activity-log-actions-cell text-right">
                          <div className="flex items-center gap-2">
                            <ActivityDetails
                              event={event}
                              onRevoke={() => onRevoke(event.id)}
                            />
                          </div>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </>
          )}
          {result.state === 'ready' && result.nextCursor && (
            <div className="activity-log-pagination">
              {pageError && (
                <p className="m-0" role="alert">
                  Older activity could not be loaded.
                </p>
              )}
              <Button
                type="button"
                variant="outline"
                className="min-h-11 cursor-pointer"
                disabled={loadingMore}
                onClick={loadOlderActivity}
              >
                {loadingMore ? 'Loading older activity…' : 'Load older activity'}
              </Button>
            </div>
          )}
        </CardContent>
      </Card>
    </section>
  )
}
