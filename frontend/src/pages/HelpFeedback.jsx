import { useEffect, useState } from 'react'
import { LifeBuoy } from 'lucide-react'
import { Badge } from '../components/ui/badge.jsx'
import { Button } from '../components/ui/button.jsx'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
} from '../components/ui/card.jsx'
import { Input } from '../components/ui/input.jsx'
import { NativeSelect } from '../components/ui/native-select.jsx'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '../components/ui/select.jsx'
import { Textarea } from '../components/ui/textarea.jsx'
import { requestJson } from '../lib/api.js'
import './HelpFeedback.css'

const reportsPath = '/api/help-feedback/reports'
const reportsLimit = '100'
const statusOptions = [
  { value: 'new', label: 'New' },
  { value: 'in_review', label: 'In review' },
  { value: 'resolved', label: 'Resolved' },
]
const categoryLabels = {
  bug: 'Bug',
  ui_ux: 'UI/UX issue',
  feature_request: 'Feature request',
}
const statusLabels = Object.fromEntries(
  statusOptions.map(({ value, label }) => [value, label]),
)
const reportTimestamp = new Intl.DateTimeFormat('en-PH', {
  dateStyle: 'medium',
  timeStyle: 'short',
  timeZone: 'Asia/Manila',
})

function readCsrfToken() {
  return document.querySelector('meta[name="csrf-token"]')?.content ?? ''
}

function formatReportTimestamp(value) {
  const timestamp = new Date(value)
  return Number.isNaN(timestamp.getTime())
    ? 'Date unavailable'
    : reportTimestamp.format(timestamp)
}

function reportQuery(status, cursor) {
  const parameters = new URLSearchParams({ limit: reportsLimit })
  if (status) parameters.set('status', status)
  if (cursor) parameters.set('cursor', cursor)
  return `${reportsPath}?${parameters}`
}

function StatusBadge({ status }) {
  const label = statusLabels[status] ?? 'Status unavailable'
  const statusClass = statusOptions.some(({ value }) => value === status)
    ? status
    : 'unknown'

  return (
    <Badge
      variant="outline"
      className={`help-feedback-status help-feedback-status--${statusClass}`}
    >
      {label}
    </Badge>
  )
}

function ReportStatusForm({ report, isSaving, onSubmit }) {
  const statusId = `help-feedback-status-${report.id}`

  return (
    <form
      className="help-feedback-report__status-form"
      onSubmit={(event) => onSubmit(event, report.id)}
    >
      <label htmlFor={statusId}>Status</label>
      <NativeSelect
        className="help-feedback-select-wrapper"
        id={statusId}
        name="status"
        defaultValue={report.status}
        required
      >
        {statusOptions.map(({ value, label }) => (
          <option key={value} value={value}>{label}</option>
        ))}
      </NativeSelect>
      <Button
        type="submit"
        variant="outline"
        className="help-feedback-secondary"
        disabled={isSaving}
      >
        {isSaving ? 'Saving…' : 'Update status'}
      </Button>
    </form>
  )
}

function ReportCard({
  report,
  isSuperAdmin,
  isSaving,
  onStatusSubmit,
}) {
  const titleId = `help-feedback-report-${report.id}`
  const createdAt = report.created_at

  return (
    <article className="help-feedback-report" aria-labelledby={titleId}>
      <Card className="help-feedback-report__surface">
        <CardContent className="help-feedback-report__content">
          <header className="help-feedback-report__header">
            <div className="help-feedback-report__title-group">
              <h3 id={titleId}>{report.title}</h3>
              <div className="help-feedback-report__meta">
                <span>{categoryLabels[report.category] ?? 'Category unavailable'}</span>
                <span aria-hidden="true">·</span>
                <time dateTime={createdAt}>
                  {formatReportTimestamp(createdAt)}
                </time>
              </div>
            </div>
            <StatusBadge status={report.status} />
          </header>

          <p className="help-feedback-report__description">
            {report.description}
          </p>

          {isSuperAdmin && (
            <ReportStatusForm
              key={`${report.id}-${report.status}`}
              report={report}
              isSaving={isSaving}
              onSubmit={onStatusSubmit}
            />
          )}
        </CardContent>
      </Card>
    </article>
  )
}

export function ReportCollection({
  result,
  isSuperAdmin,
  statusFilter,
  loadingMore,
  paginationError,
  isUpdatingStatus,
  onLoadMore,
  onRetry,
  onStatusSubmit,
}) {
  if (result.state === 'loading') {
    return (
      <Card className="help-feedback-state">
        <CardContent role="status">
          {isSuperAdmin ? 'Loading reports.' : 'Loading your reports.'}
        </CardContent>
      </Card>
    )
  }

  if (result.state === 'error') {
    return (
      <div className="help-feedback-error-state">
        <p className="help-feedback-error" role="alert">
          {isSuperAdmin
            ? 'Reports are unavailable right now.'
            : 'Your reports are unavailable right now.'}
        </p>
        <Button
          type="button"
          variant="outline"
          className="help-feedback-secondary"
          onClick={onRetry}
        >
          Try again
        </Button>
      </div>
    )
  }

  if (result.reports.length === 0) {
    const hasStatusFilter = isSuperAdmin && Boolean(statusFilter)
    const emptyTitle = isSuperAdmin
      ? hasStatusFilter
        ? 'No reports match this status'
        : 'No reports have been submitted yet'
      : 'No reports yet'
    const emptyDescription = isSuperAdmin
      ? hasStatusFilter
        ? 'Try All statuses or choose another status.'
        : 'Reports will appear here when someone submits one.'
      : 'Use the form to send your first report.'

    return (
      <Card className="help-feedback-empty">
        <CardContent role="status">
          <h3>{emptyTitle}</h3>
          <p>{emptyDescription}</p>
        </CardContent>
      </Card>
    )
  }

  return (
    <>
      <div className="help-feedback-report-list">
        {result.reports.map((report) => (
          <ReportCard
            key={report.id}
            report={report}
            isSuperAdmin={isSuperAdmin}
            isSaving={isUpdatingStatus === report.id}
            onStatusSubmit={onStatusSubmit}
          />
        ))}
      </div>
      {paginationError && (
        <p className="help-feedback-error" role="alert">
          {paginationError}
        </p>
      )}
      {result.nextCursor && (
        <Button
          type="button"
          variant="outline"
          className="help-feedback-secondary help-feedback-load-more"
          disabled={loadingMore}
          onClick={onLoadMore}
        >
          {loadingMore ? 'Loading more reports…' : 'Load more reports'}
        </Button>
      )}
    </>
  )
}

export default function HelpFeedback({ role = 'student' }) {
  const isSuperAdmin = role === 'superadmin'
  const [result, setResult] = useState({
    state: 'loading',
    reports: [],
    nextCursor: null,
  })
  const [statusFilter, setStatusFilter] = useState('')
  const [refreshKey, setRefreshKey] = useState(0)
  const [loadingMore, setLoadingMore] = useState(false)
  const [paginationError, setPaginationError] = useState('')
  const [submissionState, setSubmissionState] = useState('idle')
  const [submissionError, setSubmissionError] = useState('')
  const [submissionSuccess, setSubmissionSuccess] = useState('')
  const [statusFeedback, setStatusFeedback] = useState(null)
  const [isUpdatingStatus, setIsUpdatingStatus] = useState(null)

  useEffect(() => {
    const controller = new AbortController()

    requestJson(reportQuery(statusFilter), { signal: controller.signal })
      .then((response) => {
        if (!Array.isArray(response?.data?.reports)) {
          throw new Error('The reports response is invalid.')
        }
        setResult({
          state: 'ready',
          reports: response.data.reports,
          nextCursor: response.data.next_cursor ?? null,
        })
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setResult({
            state: 'error',
            reports: [],
            nextCursor: null,
          })
        }
      })

    return () => controller.abort()
  }, [statusFilter, refreshKey])

  function retryReports() {
    setPaginationError('')
    setResult({
      state: 'loading',
      reports: [],
      nextCursor: null,
    })
    setRefreshKey((current) => current + 1)
  }

  async function submitReport(event) {
    event.preventDefault()
    const form = event.currentTarget
    const values = new FormData(form)
    const body = new URLSearchParams({
      category: String(values.get('category') ?? ''),
      title: String(values.get('title') ?? ''),
      description: String(values.get('description') ?? ''),
      csrf_token: readCsrfToken(),
    })

    setSubmissionState('sending')
    setSubmissionError('')
    setSubmissionSuccess('')

    try {
      const response = await requestJson(reportsPath, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8',
        },
        body,
      })
      if (!response?.data?.report) {
        throw new Error('The report could not be confirmed.')
      }

      form.reset()
      setSubmissionState('success')
      setSubmissionSuccess('Your report has been submitted.')
      setRefreshKey((current) => current + 1)
    } catch (error) {
      setSubmissionState('idle')
      setSubmissionError(
        error instanceof Error
          ? error.message
          : 'Your report could not be submitted right now.',
      )
    }
  }

  async function loadMoreReports() {
    if (!result.nextCursor || loadingMore) return
    setLoadingMore(true)
    setPaginationError('')

    try {
      const response = await requestJson(
        reportQuery(statusFilter, result.nextCursor),
      )
      if (!Array.isArray(response?.data?.reports)) {
        throw new Error('The reports response is invalid.')
      }
      setResult((current) => ({
        ...current,
        reports: [...current.reports, ...response.data.reports],
        nextCursor: response.data.next_cursor ?? null,
      }))
    } catch {
      setPaginationError('More reports are unavailable right now.')
    } finally {
      setLoadingMore(false)
    }
  }

  async function updateReportStatus(event, reportId) {
    event.preventDefault()
    const values = new FormData(event.currentTarget)
    const body = new URLSearchParams({
      status: String(values.get('status') ?? ''),
      csrf_token: readCsrfToken(),
    })

    setIsUpdatingStatus(reportId)
    setStatusFeedback(null)

    try {
      const response = await requestJson(
        `/api/superadmin/help-feedback/reports/${reportId}/status`,
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8',
          },
          body,
        },
      )
      if (!response?.data?.report) {
        throw new Error('The report status could not be confirmed.')
      }

      setResult((current) => ({
        ...current,
        reports: current.reports.map((report) => (
          report.id === reportId ? response.data.report : report
        )).filter((report) => !statusFilter || report.status === statusFilter),
      }))
      setStatusFeedback({
        state: 'success',
        message: `Status updated to ${statusLabels[response.data.report.status] ?? 'the selected value'}.`,
      })
      setRefreshKey((current) => current + 1)
    } catch (error) {
      setStatusFeedback({
        state: 'error',
        message: error instanceof Error
          ? error.message
          : 'The report status could not be updated right now.',
      })
    } finally {
      setIsUpdatingStatus(null)
    }
  }

  function changeStatusFilter(status) {
    setStatusFilter(status === 'all' ? '' : status)
    setPaginationError('')
    setResult({
      state: 'loading',
      reports: [],
      nextCursor: null,
    })
  }

  return (
    <section
      className={`help-feedback-page${isSuperAdmin ? ' help-feedback-page--management' : ''}`}
      aria-labelledby="help-feedback-title"
    >
      <header className="help-feedback-page__header">
        <div className="help-feedback-page__title">
          <LifeBuoy aria-hidden="true" size={24} />
          <h1 id="help-feedback-title">Help &amp; Feedback</h1>
        </div>
        <p>
          {isSuperAdmin
            ? 'Review reports submitted by Student, Teacher, and Admin accounts.'
            : 'Tell us about an iCare issue or suggest an improvement.'}
        </p>
      </header>

      {isSuperAdmin ? (
        <section
          className="help-feedback-inbox"
          aria-labelledby="help-feedback-inbox-title"
        >
          <header className="help-feedback-inbox__header">
            <div>
              <h2 id="help-feedback-inbox-title">Report inbox</h2>
              <p>Reports are shown newest first.</p>
            </div>
            <div className="help-feedback-filter">
              <label htmlFor="help-feedback-status-filter">
                Filter by status
              </label>
              <Select
                value={statusFilter || 'all'}
                onValueChange={changeStatusFilter}
              >
                <SelectTrigger
                  id="help-feedback-status-filter"
                  className="help-feedback-status-trigger"
                  aria-label="Filter by status"
                  disabled={loadingMore}
                >
                  <SelectValue>
                    {(value) => (
                      value === 'all' ? 'All statuses' : statusLabels[value]
                    )}
                  </SelectValue>
                </SelectTrigger>
                <SelectContent className="help-feedback-status-content">
                  <SelectItem value="all">All statuses</SelectItem>
                  {statusOptions.map(({ value, label }) => (
                    <SelectItem key={value} value={value}>{label}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </header>

          {statusFeedback && (
            <p
              className={`help-feedback-feedback help-feedback-feedback--${statusFeedback.state}`}
              role={statusFeedback.state === 'error' ? 'alert' : 'status'}
            >
              {statusFeedback.message}
            </p>
          )}

          <ReportCollection
            result={result}
            isSuperAdmin
            statusFilter={statusFilter}
            loadingMore={loadingMore}
            paginationError={paginationError}
            isUpdatingStatus={isUpdatingStatus}
            onLoadMore={loadMoreReports}
            onRetry={retryReports}
            onStatusSubmit={updateReportStatus}
          />
        </section>
      ) : (
        <div className="help-feedback-submitter-layout">
          <Card className="help-feedback-form-panel">
            <CardHeader className="help-feedback-form-panel__header">
              <h2 id="help-feedback-form-title">Send a report</h2>
              <CardDescription>
                Share a clear description so the iCare team can review it.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form className="help-feedback-form" onSubmit={submitReport}>
                <div className="help-feedback-field">
                  <label htmlFor="help-feedback-category">Category</label>
                  <NativeSelect
                    className="help-feedback-select-wrapper"
                    id="help-feedback-category"
                    name="category"
                    defaultValue=""
                    required
                  >
                    <option value="" disabled>Choose a category</option>
                    <option value="bug">Bug</option>
                    <option value="ui_ux">UI/UX issue</option>
                    <option value="feature_request">Feature request</option>
                  </NativeSelect>
                </div>

                <div className="help-feedback-field">
                  <label htmlFor="help-feedback-report-title">Title</label>
                  <Input
                    id="help-feedback-report-title"
                    name="title"
                    type="text"
                    autoComplete="off"
                    minLength={1}
                    maxLength={160}
                    required
                  />
                </div>

                <div className="help-feedback-field">
                  <label htmlFor="help-feedback-description">Description</label>
                  <Textarea
                    id="help-feedback-description"
                    name="description"
                    rows={5}
                    minLength={1}
                    maxLength={4000}
                    aria-describedby="help-feedback-report-privacy"
                    required
                  />
                </div>

                <p
                  className="help-feedback-privacy"
                  id="help-feedback-report-privacy"
                >
                  Please do not include a child&apos;s full name or private
                  information in your report.
                </p>

                {submissionError && (
                  <p className="help-feedback-error" role="alert">
                    {submissionError}
                  </p>
                )}
                {submissionSuccess && (
                  <p className="help-feedback-feedback help-feedback-feedback--success" role="status">
                    {submissionSuccess}
                  </p>
                )}

                <Button
                  type="submit"
                  className="help-feedback-primary"
                  disabled={submissionState === 'sending'}
                >
                  {submissionState === 'sending'
                    ? 'Submitting…'
                    : 'Submit report'}
                </Button>
              </form>
            </CardContent>
          </Card>

          <section
            className="help-feedback-history"
            aria-labelledby="help-feedback-history-title"
          >
            <header className="help-feedback-history__header">
              <h2 id="help-feedback-history-title">My reports</h2>
              <p>Only reports submitted by your account appear here.</p>
            </header>
            <ReportCollection
              result={result}
              isSuperAdmin={false}
              statusFilter={statusFilter}
              loadingMore={loadingMore}
              paginationError={paginationError}
              isUpdatingStatus={null}
              onLoadMore={loadMoreReports}
              onRetry={retryReports}
              onStatusSubmit={updateReportStatus}
            />
          </section>
        </div>
      )}
    </section>
  )
}
