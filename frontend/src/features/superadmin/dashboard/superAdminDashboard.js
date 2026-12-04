import { requestJson } from '../../../lib/api.js'
import { formatManila, isMaintenanceState } from '../settings/maintenanceMode.js'

const eventNames = {
  'session.login': 'Logged in',
  'session.logout': 'Logged out',
  'session.revoked': 'Ended a session',
}

const isCount = (value) => Number.isSafeInteger(value) && value >= 0

const hasCounts = (value, keys) => keys.every((key) => isCount(value?.[key]))

const isRows = (value, label) => Array.isArray(value)
  && value.every((row) => typeof row?.[label] === 'string' && isCount(row.count))

const dateTime = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' })

const daycareEvents = {
  enrollment: ['Enrollment', 'New student enrolled'],
  attendance: ['Attendance', 'Attendance recorded'],
  teacher: ['Teacher', 'Teacher account added'],
  class: ['Class', 'Class added'],
}

export const describeDaycareEvent = ({ kind, occurred_at: occurredAt }) => ({
  kind,
  label: daycareEvents[kind][0],
  details: daycareEvents[kind][1],
  time: dateTime.format(new Date(occurredAt)),
})

const isSchoolYear = (value) => value === null
  || (typeof value?.name === 'string' && isCount(value.classes))

const isEvents = (value) => Array.isArray(value)
  && value.every((event) => Object.hasOwn(daycareEvents, event?.kind)
    && !Number.isNaN(Date.parse(event.occurred_at)))

export async function getSuperAdminDashboard(sendRequest = requestJson) {
  const response = await sendRequest('/api/superadmin/dashboard', { method: 'GET' })
  const data = response?.data
  if (
    !hasCounts(data?.metrics, ['admins', 'teachers', 'students', 'activities'])
    || !hasCounts(data.attendance, ['present', 'absent'])
    || !isRows(data.enrollmentHistory, 'month')
    || data.enrollmentHistory.length !== 6
    || !isRows(data.classCounts, 'class')
    || !hasCounts(data.helpReports, ['new', 'inReview'])
    || !isCount(data.activeUsers)
    || !isSchoolYear(data.schoolYear)
    || !isEvents(data.recentActivity)
  ) {
    throw new Error('The dashboard response is invalid.')
  }
  return data
}

export async function getLatestAnnouncements(sendRequest = requestJson) {
  const response = await sendRequest(
    '/api/superadmin/announcements?status=published&limit=3',
    { method: 'GET' },
  )
  const announcements = response?.data?.announcements
  if (!Array.isArray(announcements)) {
    throw new Error('The announcements response is invalid.')
  }
  return announcements.map((item) => ({
    id: item.id,
    title: item.title,
    time: item.published_at ? dateTime.format(new Date(item.published_at)) : '',
  }))
}

export async function getMaintenanceStatus(sendRequest = requestJson) {
  const response = await sendRequest('/api/superadmin/settings/maintenance', { method: 'GET' })
  const data = response?.data
  if (!isMaintenanceState(data)) {
    throw new Error('The maintenance response is invalid.')
  }
  if (data.state === 'off') return 'Off'
  return data.state === 'active'
    ? `On until ${formatManila(data.window.ends_at)}`
    : `Scheduled for ${formatManila(data.window.starts_at)}`
}

export async function getActivityLogs(sendRequest = requestJson) {
  const response = await sendRequest('/api/superadmin/activity?limit=5', { method: 'GET' })
  const events = response?.data?.events
  if (!Array.isArray(events)) {
    throw new Error('The activity response is invalid.')
  }
  return events.map((event) => {
    const action = eventNames[event.kind] ?? 'Activity'
    return {
      kind: event.kind,
      label: event.actor_name,
      details: event.source === 'settings'
        ? event.summary
        : event.kind === 'session.revoked' && event.target_name
          ? `${action} for ${event.target_name}`
          : action,
      time: dateTime.format(new Date(event.occurred_at)),
    }
  })
}
