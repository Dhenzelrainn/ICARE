import { useId, useMemo, useRef, useState } from 'react'
import {
  Bell,
  BookOpenText,
  Building2,
  CalendarCheck2,
  GraduationCap,
  Puzzle,
  Search,
  UserRoundPlus,
  UsersRound,
} from 'lucide-react'
import {
  Area,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Line,
  LineChart,
  Legend,
  Pie,
  PieChart,
  XAxis,
  YAxis,
} from 'recharts'
import {
  ChartContainer,
  ChartLegendContent,
  ChartTooltip,
  ChartTooltipContent,
} from '../components/ui/chart'
import { Card, CardContent, CardHeader } from '../components/ui/card'
import { Input } from '../components/ui/input'
import {
  getSuperAdminNotifications,
  markSuperAdminNotificationRead,
} from '../features/superAdminNotifications.js'

const metricDefinitions = [
  { key: 'admins', label: 'Admins', Icon: UsersRound },
  { key: 'teachers', label: 'Teachers', Icon: GraduationCap },
  { key: 'students', label: 'Enrolled students', Icon: BookOpenText },
  { key: 'activities', label: 'Activities', Icon: Puzzle },
]

const activityIcons = {
  enrollment: UserRoundPlus,
  attendance: CalendarCheck2,
  learning: BookOpenText,
  teacher: GraduationCap,
  class: Building2,
}

const attendanceColors = [
  'var(--color-attendance-present)',
  'var(--color-danger)',
  'var(--color-attendance-late)',
]

const enrollmentChartConfig = {
  count: { label: 'Enrolled students', color: 'var(--chart-1)' },
}

const attendanceChartConfig = {
  Present: { label: 'Present', color: 'var(--color-attendance-present)' },
  Absent: { label: 'Absent', color: 'var(--color-danger)' },
  Late: { label: 'Late', color: 'var(--color-attendance-late)' },
}

const classChartConfig = {
  count: { label: 'Students', color: 'var(--chart-1)' },
}

function previewItems(data) {
  if (!data || data.page !== 'superadmin-dashboard') return null
  return data
}

function isCount(value) {
  return Number.isFinite(value) && value >= 0
}

function containsQuery(value, query) {
  return String(value ?? '').toLocaleLowerCase().includes(query)
}

function formatCount(value) {
  return new Intl.NumberFormat().format(value)
}

function MetricSparkline({ data }) {
  return (
    <ChartContainer
      config={enrollmentChartConfig}
      className="dashboard-metric__sparkline-chart"
    >
      <LineChart data={data} margin={{ top: 4, right: 2, bottom: 4, left: 2 }}>
        <Line
          dataKey="count"
          stroke="var(--color-count)"
          strokeWidth={2}
          dot={false}
          activeDot={false}
          isAnimationActive={false}
        />
      </LineChart>
    </ChartContainer>
  )
}

function DashboardBreadcrumb() {
  return (
    <nav className="dashboard-breadcrumb" aria-label="Breadcrumb">
      <ol>
        <li><span>Super Admin</span></li>
        <li aria-current="page"><span>Dashboard</span></li>
      </ol>
    </nav>
  )
}

function formatNotificationTime(value) {
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(new Date(value))
}

function DashboardNotifications() {
  const [page, setPage] = useState(null)
  const [loadState, setLoadState] = useState('idle')
  const [loadError, setLoadError] = useState(false)
  const [isLoadingMore, setIsLoadingMore] = useState(false)
  const [moreError, setMoreError] = useState(false)
  const [pendingReadIds, setPendingReadIds] = useState(() => new Set())
  const [readErrors, setReadErrors] = useState(() => new Set())
  const requestSequence = useRef(0)
  const panelId = useId()
  const headingId = useId()

  async function loadNotifications(cursor = null, append = false) {
    const requestId = ++requestSequence.current
    if (append) {
      setIsLoadingMore(true)
      setMoreError(false)
    } else {
      setPage(null)
      setLoadState('loading')
      setLoadError(false)
      setIsLoadingMore(false)
      setMoreError(false)
    }

    try {
      const nextPage = await getSuperAdminNotifications(cursor)
      if (requestSequence.current !== requestId) return

      setPage((current) => {
        if (!append || !current) return nextPage
        const existingIds = new Set(current.items.map((item) => item.id))
        return {
          ...nextPage,
          items: [
            ...current.items,
            ...nextPage.items.filter((item) => !existingIds.has(item.id)),
          ],
        }
      })
      setLoadState('ready')
    } catch {
      if (requestSequence.current !== requestId) return
      if (append) {
        setMoreError(true)
      } else {
        setLoadError(true)
        setLoadState('error')
      }
    } finally {
      if (requestSequence.current === requestId) {
        setIsLoadingMore(false)
      }
    }
  }

  function handleNotificationsToggle(event) {
    if (event.currentTarget.open) {
      void loadNotifications(null)
      return
    }
    requestSequence.current += 1
  }

  async function handleMarkRead(notification) {
    if (pendingReadIds.has(notification.id) || isLoadingMore) return

    setPendingReadIds((current) => new Set(current).add(notification.id))
    setReadErrors((current) => {
      const next = new Set(current)
      next.delete(notification.id)
      return next
    })

    const csrfToken =
      document.querySelector('meta[name="csrf-token"]')?.content ?? ''
    try {
      const result = await markSuperAdminNotificationRead(
        notification.id,
        csrfToken,
      )
      setPage((current) => {
        if (!current) return current
        let markedUnread = false
        const items = current.items.map((item) => {
          if (item.id !== result.id || item.read_at !== null) return item
          markedUnread = true
          return { ...item, read_at: result.read_at }
        })
        return {
          ...current,
          items,
          unread_count: markedUnread
            ? Math.max(0, current.unread_count - 1)
            : current.unread_count,
        }
      })
    } catch {
      setReadErrors((current) => new Set(current).add(notification.id))
    } finally {
      setPendingReadIds((current) => {
        const next = new Set(current)
        next.delete(notification.id)
        return next
      })
    }
  }

  return (
    <details
      className="dashboard-notifications"
      onToggle={handleNotificationsToggle}
    >
      <summary aria-controls={panelId}>
        <Bell aria-hidden="true" size={18} />
        <span>Notifications</span>
        {page && (
          <span
            className="dashboard-notifications__unread-count"
            aria-live="polite"
          >
            {formatCount(page.unread_count)} unread
          </span>
        )}
      </summary>
      <div
        className="dashboard-notifications__panel"
        id={panelId}
        aria-labelledby={headingId}
      >
        <h2 id={headingId}>Notifications</h2>
        {loadState === 'loading' && (
          <p className="dashboard-notifications__state" role="status" aria-busy="true">
            Loading notifications
          </p>
        )}
        {loadState === 'error' && loadError && (
          <div className="dashboard-notifications__error" role="alert">
            <p>Notifications are unavailable right now.</p>
            <button
              className="dashboard-notifications__button"
              type="button"
              onClick={() => void loadNotifications(null)}
            >
              Try again
            </button>
          </div>
        )}
        {loadState === 'ready' && page && page.items.length === 0 && (
          <p className="dashboard-notifications__state" role="status">
            No operational alerts yet. Committed audit-retention changes will appear here.
          </p>
        )}
        {loadState === 'ready' && page && page.items.length > 0 && (
          <>
            <ol
              className="dashboard-notifications__list"
              aria-label="Operational notifications"
            >
              {page.items.map((notification) => {
                const isRead = notification.read_at !== null
                const isPending = pendingReadIds.has(notification.id)
                const hasReadError = readErrors.has(notification.id)

                return (
                  <li
                    className={`dashboard-notification${isRead ? ' dashboard-notification--read' : ' dashboard-notification--unread'}`}
                    key={notification.id}
                  >
                    <p className="dashboard-notification__summary">
                      {notification.summary}
                    </p>
                    <dl className="dashboard-notification__times">
                      <div>
                        <dt>Received</dt>
                        <dd>
                          <time dateTime={notification.created_at}>
                            {formatNotificationTime(notification.created_at)}
                          </time>
                        </dd>
                      </div>
                      {notification.effective_at && (
                        <div>
                          <dt>Scheduled for</dt>
                          <dd>
                            <time dateTime={notification.effective_at}>
                              {formatNotificationTime(notification.effective_at)}
                            </time>
                          </dd>
                        </div>
                      )}
                    </dl>
                    <div className="dashboard-notification__actions">
                      <span className="dashboard-notification__read-state">
                        {isRead ? 'Read' : 'Unread'}
                      </span>
                      {!isRead && (
                        <button
                          className="dashboard-notifications__button"
                          type="button"
                          disabled={isPending || isLoadingMore}
                          onClick={() => void handleMarkRead(notification)}
                        >
                          {isPending ? 'Marking as read' : 'Mark as read'}
                        </button>
                      )}
                    </div>
                    {hasReadError && (
                      <p className="dashboard-notification__error" role="alert">
                        This notification could not be marked as read. Try again.
                      </p>
                    )}
                  </li>
                )
              })}
            </ol>
            {moreError && (
              <p className="dashboard-notifications__error" role="alert">
                Older notifications could not be loaded.
              </p>
            )}
            {isLoadingMore && (
              <p className="dashboard-notifications__state" role="status" aria-busy="true">
                Loading older notifications
              </p>
            )}
            {page.next_cursor && (
              <button
                className="dashboard-notifications__button dashboard-notifications__load-more"
                type="button"
                disabled={isLoadingMore || pendingReadIds.size > 0}
                onClick={() => void loadNotifications(page.next_cursor, true)}
              >
                {isLoadingMore
                  ? 'Loading older notifications'
                  : moreError
                    ? 'Try loading older notifications again'
                    : 'Load older notifications'}
              </button>
            )}
          </>
        )}
      </div>
    </details>
  )
}

function DashboardToolbar({ search, onSearchChange }) {
  return (
    <header className="dashboard-toolbar">
      <DashboardBreadcrumb />
      <div className="dashboard-toolbar__tools">
        <form
          className="dashboard-search"
          role="search"
          onSubmit={(event) => event.preventDefault()}
        >
          <label
            className="dashboard-search__label visually-hidden"
            htmlFor="dashboard-search"
          >
            Search dashboard
          </label>
          <span className="dashboard-search__control">
            <Search aria-hidden="true" size={18} />
            <Input
              id="dashboard-search"
              type="search"
              autoComplete="off"
              placeholder="Filter sample data"
              aria-controls="dashboard-data"
              aria-describedby="dashboard-search-hint"
              value={search}
              onChange={(event) => onSearchChange(event.target.value)}
            />
          </span>
          <span className="visually-hidden" id="dashboard-search-hint">
            Filters the visible dashboard sample as you type.
          </span>
        </form>

        <DashboardNotifications />

        <div className="dashboard-account" role="group" aria-label="Current account">
          <span className="dashboard-account__avatar" aria-hidden="true">SA</span>
          <span className="dashboard-account__name">Super Admin</span>
        </div>
      </div>
    </header>
  )
}

function MetricCard({ label, value, Icon, history }) {
  return (
    <Card className="dashboard-metric">
      <article className="dashboard-metric__article">
        <CardHeader className="dashboard-metric__top">
          <h3>{label}</h3>
          <Icon aria-hidden="true" size={24} />
        </CardHeader>
        <CardContent className="dashboard-metric__content">
          <div className="dashboard-metric__body">
            <span className="dashboard-metric__value">{formatCount(value)}</span>
            {history && (
              <div className="dashboard-metric__sparkline" aria-hidden="true">
                <MetricSparkline data={history} />
              </div>
            )}
          </div>
          <span className="dashboard-metric__detail">Sample count</span>
        </CardContent>
      </article>
    </Card>
  )
}

function EnrollmentPanel({ data }) {
  const fillId = useId()

  return (
    <Card className="dashboard-chart dashboard-chart--enrollment">
      <article
        className="dashboard-chart__article"
        aria-labelledby="enrollment-chart-title"
      >
        <CardHeader className="dashboard-chart__header">
          <div>
            <h2 id="enrollment-chart-title">Student enrollment</h2>
            <p>Monthly enrollment in the local preview sample.</p>
          </div>
        </CardHeader>
        <CardContent className="dashboard-chart__content">
          {data ? (
            <>
              <div
                className="dashboard-chart__visual"
                role="img"
                aria-label="Monthly student enrollment sample"
              >
                <ChartContainer
                  config={enrollmentChartConfig}
                  className="dashboard-chart__container"
                >
                  <ComposedChart
                    data={data}
                    margin={{ top: 24, right: 12, bottom: 26, left: 20 }}
                  >
                    <defs>
                      <linearGradient id={fillId} x1="0%" y1="0%" x2="0%" y2="100%">
                        <stop offset="0%" stopColor="var(--color-count)" stopOpacity={0.22} />
                        <stop offset="100%" stopColor="var(--color-count)" stopOpacity={0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid vertical={false} stroke="var(--color-border)" />
                    <XAxis
                      dataKey="month"
                      tickLine={false}
                      axisLine={false}
                      tick={{ fill: 'var(--color-muted)', fontSize: 12 }}
                      label={{
                        value: 'Enrollment month',
                        position: 'insideBottom',
                        offset: -18,
                        fill: 'var(--color-muted)',
                        fontSize: 12,
                      }}
                    />
                    <YAxis
                      allowDecimals={false}
                      width={36}
                      tickLine={false}
                      axisLine={false}
                      tick={{ fill: 'var(--color-muted)', fontSize: 12 }}
                      label={{
                        value: 'Enrolled students',
                        angle: -90,
                        position: 'insideLeft',
                        offset: 8,
                        style: {
                          textAnchor: 'middle',
                          fill: 'var(--color-muted)',
                          fontSize: 12,
                        },
                      }}
                    />
                    <ChartTooltip
                      content={
                        <ChartTooltipContent
                          nameKey="count"
                          labelFormatter={(label) => `Enrollment in ${label}`}
                        />
                      }
                    />
                    <Legend
                      align="right"
                      verticalAlign="top"
                      content={<ChartLegendContent />}
                    />
                    <Area
                      type="monotone"
                      dataKey="count"
                      baseValue={0}
                      stroke="none"
                      fill={`url(#${fillId})`}
                      fillOpacity={1}
                      activeDot={false}
                      legendType="none"
                      tooltipType="none"
                      isAnimationActive={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="count"
                      stroke="var(--color-count)"
                      strokeWidth={3}
                      isAnimationActive={false}
                      dot={{
                        r: 4,
                        fill: 'var(--color-canvas)',
                        stroke: 'var(--color-count)',
                        strokeWidth: 2,
                      }}
                      activeDot={{ r: 6 }}
                    />
                  </ComposedChart>
                </ChartContainer>
              </div>
              <ol className="enrollment-chart-data" aria-label="Sample enrollment by month">
                {data.map((item) => (
                  <li className="enrollment-chart-data__item" key={item.month}>
                    <span>{item.month}</span>
                    <strong>{formatCount(item.count)}</strong>
                  </li>
                ))}
              </ol>
            </>
          ) : (
            <p className="dashboard-chart__empty" role="status">
              Enrollment data is unavailable. Sample values appear only in the local preview.
            </p>
          )}
        </CardContent>
      </article>
    </Card>
  )
}

function AttendancePanel({ data }) {
  const records = data
    ? [
        { label: 'Present', value: data.present },
        { label: 'Absent', value: data.absent },
        { label: 'Late', value: data.late },
      ]
    : []
  const total = records.reduce((sum, item) => sum + item.value, 0)

  return (
    <Card className="dashboard-chart dashboard-chart--attendance">
      <article
        className="dashboard-chart__article"
        aria-labelledby="attendance-chart-title"
      >
        <CardHeader className="dashboard-chart__header">
          <div>
            <h2 id="attendance-chart-title">Attendance today</h2>
            <p>Attendance status in the local preview sample.</p>
          </div>
        </CardHeader>
        <CardContent className="dashboard-chart__content">
          {data ? (
            <div className="attendance-layout">
              <div
                className="attendance-donut-wrap"
                role="img"
                aria-label={`Attendance sample: ${records.map(({ label, value }) => `${label} ${formatCount(value)}`).join(', ')}`}
              >
                <ChartContainer
                  config={attendanceChartConfig}
                  className="dashboard-chart__container"
                >
                  <PieChart>
                    <Pie
                      data={records}
                      dataKey="value"
                      nameKey="label"
                      innerRadius="58%"
                      outerRadius="86%"
                      paddingAngle={1}
                      stroke="var(--color-ink)"
                      strokeWidth={1.5}
                      isAnimationActive={false}
                    >
                      {records.map((record, index) => (
                        <Cell key={record.label} fill={attendanceColors[index]} />
                      ))}
                    </Pie>
                    <ChartTooltip
                      content={
                        <ChartTooltipContent nameKey="label" hideLabel />
                      }
                    />
                  </PieChart>
                </ChartContainer>
                <div className="attendance-donut__center" aria-hidden="true">
                  <strong>{formatCount(total)}</strong>
                  <span>records</span>
                </div>
              </div>
              <ul className="attendance-legend" aria-label="Attendance sample totals">
                {records.map((record, index) => (
                  <li key={record.label}>
                    <span
                      className={`attendance-legend__key attendance-legend__key--${record.label.toLowerCase()}`}
                      style={{ backgroundColor: attendanceColors[index] }}
                      aria-hidden="true"
                    />
                    <span>{attendanceChartConfig[record.label].label}</span>
                    <strong>{formatCount(record.value)}</strong>
                  </li>
                ))}
              </ul>
            </div>
          ) : (
            <p className="dashboard-chart__empty" role="status">
              Attendance data is unavailable. Sample values appear only in the local preview.
            </p>
          )}
        </CardContent>
      </article>
    </Card>
  )
}

function ActivityPanel({ activities }) {
  return (
    <Card className="recent-activity dashboard-panel">
      <section aria-labelledby="recent-activity-title">
        <header className="dashboard-panel__header">
          <div>
            <h2 id="recent-activity-title">Recent activity</h2>
            <p>Sample activity from the local preview, not a live event feed.</p>
          </div>
        </header>
        <CardContent className="dashboard-panel__content">
          {activities.length ? (
            <ol className="activity-feed">
              {activities.map((event, index) => {
                const Icon = activityIcons[event.kind] ?? Puzzle
                return (
                  <li className="activity-feed__item" key={`${event.kind}-${index}`}>
                    <span className="activity-feed__icon" aria-hidden="true">
                      <Icon size={20} />
                    </span>
                    <div className="activity-feed__copy">
                      <strong>{event.label}</strong>
                      <p>{event.details}</p>
                    </div>
                    <span className="activity-feed__time">{event.time}</span>
                  </li>
                )
              })}
            </ol>
          ) : (
            <p className="dashboard-panel__empty" role="status">
              Live activity is unavailable. Sample events appear only in the local preview.
            </p>
          )}
        </CardContent>
      </section>
    </Card>
  )
}

function LeaderboardPanel({ learners }) {
  return (
    <Card className="learning-leaderboard dashboard-panel">
      <section aria-labelledby="leaderboard-title">
        <header className="dashboard-panel__header">
          <div>
            <h2 id="leaderboard-title">Learning leaderboard</h2>
            <p>Example scores for preview only.</p>
          </div>
        </header>
        <CardContent className="dashboard-panel__content">
          {learners.length ? (
            <ol className="leaderboard">
              {learners.map((learner, index) => (
                <li className="leaderboard__item" key={`${learner.student}-${index}`}>
                  <span className="leaderboard__rank" aria-label={`Rank ${index + 1}`}>
                    {index + 1}
                  </span>
                  <span className="leaderboard__name">{learner.student}</span>
                  <span className="leaderboard__score">{formatCount(learner.score)} pts</span>
                </li>
              ))}
            </ol>
          ) : (
            <p className="dashboard-panel__empty" role="status">
              Learning scores are unavailable. Sample scores appear only in the local preview.
            </p>
          )}
        </CardContent>
      </section>
    </Card>
  )
}

function ClassCountsPanel({ classes }) {
  return (
    <Card className="dashboard-chart dashboard-chart--classes">
      <article
        className="dashboard-chart__article"
        aria-labelledby="class-chart-title"
      >
        <CardHeader className="dashboard-chart__header">
          <div>
            <h2 id="class-chart-title">Students per class</h2>
            <p>Example class counts, local preview only.</p>
          </div>
        </CardHeader>
        <CardContent className="dashboard-chart__content">
          {classes.length ? (
            <>
              <div
                className="dashboard-chart__visual dashboard-chart__visual--bar"
                role="img"
                aria-label="Sample students per class"
              >
                <ChartContainer
                  config={classChartConfig}
                  className="dashboard-chart__container"
                >
                  <BarChart
                    data={classes}
                    layout="vertical"
                    margin={{ top: 4, right: 16, bottom: 22, left: 8 }}
                  >
                    <CartesianGrid horizontal={false} stroke="var(--color-border)" />
                    <XAxis
                      type="number"
                      allowDecimals={false}
                      tickLine={false}
                      axisLine={false}
                      tick={{ fill: 'var(--color-muted)', fontSize: 12 }}
                      label={{
                        value: 'Students',
                        position: 'insideBottom',
                        offset: -16,
                        fill: 'var(--color-muted)',
                        fontSize: 12,
                      }}
                    />
                    <YAxis
                      type="category"
                      dataKey="class"
                      width={72}
                      tickLine={false}
                      axisLine={false}
                      tick={{ fill: 'var(--color-text)', fontSize: 12 }}
                      label={{
                        value: 'Class',
                        angle: -90,
                        position: 'insideLeft',
                        offset: 0,
                        style: {
                          textAnchor: 'middle',
                          fill: 'var(--color-muted)',
                          fontSize: 12,
                        },
                      }}
                    />
                    <ChartTooltip
                      content={
                        <ChartTooltipContent
                          nameKey="count"
                          labelFormatter={(label) => label}
                        />
                      }
                    />
                    <Bar
                      dataKey="count"
                      name="Students"
                      fill="var(--color-count)"
                      radius={[0, 4, 4, 0]}
                      maxBarSize={24}
                      isAnimationActive={false}
                    />
                  </BarChart>
                </ChartContainer>
              </div>
              <ol
                className="visually-hidden"
                aria-label="Sample students per class values"
              >
                {classes.map(({ class: className, count }) => (
                  <li key={className}>{className}: {formatCount(count)} students</li>
                ))}
              </ol>
            </>
          ) : (
            <p className="dashboard-chart__empty" role="status">
              Class counts are unavailable. Sample data appears only in the local preview.
            </p>
          )}
        </CardContent>
      </article>
    </Card>
  )
}

export default function SuperAdminDashboard({ previewData }) {
  const data = previewItems(previewData)
  const [search, setSearch] = useState('')
  const query = search.trim().toLocaleLowerCase()

  const metrics = useMemo(() => {
    if (!data?.metrics) return []
    return metricDefinitions
      .filter(({ key }) => isCount(data.metrics[key]))
      .map((definition) => ({ ...definition, value: data.metrics[definition.key] }))
  }, [data])
  const visibleMetrics = metrics.filter((metric) =>
    containsQuery(`${metric.label} ${metric.value}`, query),
  )
  const enrollment = Array.isArray(data?.enrollmentHistory)
    ? data.enrollmentHistory.filter(
        (item) => item && typeof item.month === 'string' && isCount(item.count),
      )
    : []
  const attendance = data?.attendance
    && ['present', 'absent', 'late'].every((key) => isCount(data.attendance[key]))
    ? data.attendance
    : null
  const activities = Array.isArray(data?.recentActivities)
    ? data.recentActivities.filter(
        (item) => item && [item.kind, item.label, item.details, item.time].every(
          (value) => typeof value === 'string',
        ),
      )
    : []
  const classes = Array.isArray(data?.classCounts)
    ? data.classCounts.filter(
        (item) => item && typeof item.class === 'string' && isCount(item.count),
      )
    : []
  const learners = Array.isArray(data?.learningLeaderboard)
    ? data.learningLeaderboard.filter(
        (item) => item && typeof item.student === 'string' && isCount(item.score),
      )
    : []

  const enrollmentMatches = containsQuery(
    `Student enrollment Monthly enrollment ${enrollment.map(({ month, count }) => `${month} ${count}`).join(' ')}`,
    query,
  )
  const attendanceMatches = containsQuery(
    `Attendance today Attendance status ${attendance ? `${attendance.present} ${attendance.absent} ${attendance.late}` : ''}`,
    query,
  )
  const visibleActivities = activities.filter((item) =>
    containsQuery(`${item.label} ${item.details} ${item.time}`, query),
  )
  const visibleClasses = classes.filter((item) =>
    containsQuery(`${item.class} ${item.count}`, query),
  )
  const visibleLearners = learners.filter((item) =>
    containsQuery(`${item.student} ${item.score}`, query),
  )
  const matchCount = visibleMetrics.length
    + (enrollment.length && enrollmentMatches ? 1 : 0)
    + (attendance && attendanceMatches ? 1 : 0)
    + visibleActivities.length
    + visibleLearners.length
    + visibleClasses.length

  const filteredEnrollment = query && !enrollmentMatches ? [] : enrollment
  const filteredAttendance = query && !attendanceMatches ? null : attendance
  const allSampleItems = metrics.length + enrollment.length + Number(Boolean(attendance))
    + activities.length + classes.length + learners.length

  return (
    <div className="superadmin-page">
      <DashboardToolbar search={search} onSearchChange={setSearch} />

      <header className="dashboard-welcome">
        <div>
          <h1>Super Admin Dashboard</h1>
          <p>A quick look at accounts, attendance, and learning activity.</p>
        </div>
        {data && (
          <p className="fixture-notice" role="status">
            <span aria-hidden="true">i</span>
            <span>Demo preview: sample values, not live records</span>
          </p>
        )}
      </header>

      <div
        className="visually-hidden"
        role="status"
        aria-live="polite"
        aria-atomic="true"
      >
        {query
          ? `${matchCount} dashboard sample items match ${search.trim()}.`
          : data
            ? 'Showing all dashboard sample data.'
            : 'No sample dashboard data is loaded.'}
      </div>
      {query && matchCount === 0 && (
        <div className="dashboard-search-empty" role="status">
          No dashboard sample data matches that search.
        </div>
      )}

      <div className="dashboard-data" id="dashboard-data">
        <section className="dashboard-metrics" aria-label="Dashboard metrics">
          <h2 className="visually-hidden">Summary metrics</h2>
          {data && metrics.length ? (
            visibleMetrics.map(({ key, ...metric }) => (
              <MetricCard
                key={key}
                {...metric}
                history={key === 'students' && enrollment.length > 1 ? enrollment : null}
              />
            ))
          ) : (
            <p className="dashboard-empty" role="status">
              Live dashboard data is unavailable pending review of Super Admin read
              permissions. Sample values appear only in the local preview.
            </p>
          )}
        </section>

        <section className="dashboard-chart-grid" aria-label="Dashboard charts">
          <EnrollmentPanel data={filteredEnrollment.length ? filteredEnrollment : null} />
          <AttendancePanel data={filteredAttendance} />
          <ActivityPanel activities={query ? visibleActivities : activities} />
          <LeaderboardPanel learners={query ? visibleLearners : learners} />
          <ClassCountsPanel classes={query ? visibleClasses : classes} />
        </section>
      </div>

      <span className="visually-hidden" aria-live="polite">
        {allSampleItems === 0 ? 'Sample dashboard data is not available.' : ''}
      </span>
    </div>
  )
}
