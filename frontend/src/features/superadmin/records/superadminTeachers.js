import { requestJson } from '../../../lib/api.js'

const teacherFields = ['id', 'username', 'role', 'status', 'created_at']
const listFields = ['data', 'pagination', 'search', 'view']
const paginationFields = ['page', 'pageSize', 'hasPrevious', 'hasNext']
const pageSize = 100
const maxPage = Math.floor(Number.MAX_SAFE_INTEGER / pageSize) + 1
const uuidPattern = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i
const timestampPattern = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?(Z|[+-](\d{2}):(\d{2}))$/

const searchableFields = [
  'id',
  'name',
  'username',
  'email',
  'mobile_number',
  'status',
  'created_at',
]

function hasExactKeys(value, fields) {
  return (
    value !== null
    && typeof value === 'object'
    && !Array.isArray(value)
    && Object.keys(value).length === fields.length
    && fields.every((field) => Object.hasOwn(value, field))
  )
}

function normalizePage(page) {
  return Number.isSafeInteger(page) && page > 0
    ? Math.min(page, maxPage)
    : 1
}

function isValidTimestamp(value) {
  const match = timestampPattern.exec(value)
  if (!match) return false

  const [, yearText, monthText, dayText, hourText, minuteText, secondText, zone, offsetHourText, offsetMinuteText] = match
  const year = Number(yearText)
  const month = Number(monthText)
  const day = Number(dayText)
  const hour = Number(hourText)
  const minute = Number(minuteText)
  const second = Number(secondText)
  const daysInMonth = [
    31,
    year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0) ? 29 : 28,
    31,
    30,
    31,
    30,
    31,
    31,
    30,
    31,
    30,
    31,
  ]
  const offsetHour = Number(offsetHourText ?? 0)
  const offsetMinute = Number(offsetMinuteText ?? 0)

  return (
    year > 0
    && month >= 1
    && month <= 12
    && day >= 1
    && day <= daysInMonth[month - 1]
    && hour <= 23
    && minute <= 59
    && second <= 59
    && (zone === 'Z' || (offsetHour <= 23 && offsetMinute <= 59))
    && Number.isFinite(Date.parse(value))
  )
}

function isValidTeacherRow(row, statuses) {
  return (
    hasExactKeys(row, teacherFields)
    && teacherFields.every((field) => typeof row[field] === 'string')
    && uuidPattern.test(row.id)
    && row.role === 'Teacher'
    && statuses.includes(row.status)
    && isValidTimestamp(row.created_at)
  )
}

export function buildSuperAdminTeachersUrl({
  view = 'active',
  search = '',
  page = 1,
} = {}) {
  if (!['active', 'archived'].includes(view)) {
    throw new TypeError('Teacher view must be active or archived.')
  }

  const parameters = new URLSearchParams()
  const trimmedSearch = String(search ?? '').trim()
  const selectedPage = normalizePage(page)
  parameters.set('view', view)
  if (trimmedSearch) parameters.set('search', trimmedSearch)
  if (selectedPage > 1) parameters.set('page', String(selectedPage))

  return `/api/superadmin/teachers?${parameters.toString()}`
}

export function buildSuperAdminTeacherDetailUrl(teacherId) {
  if (typeof teacherId !== 'string' || !uuidPattern.test(teacherId)) {
    throw new TypeError('Teacher ID must be a UUID.')
  }

  return `/api/superadmin/teachers/${encodeURIComponent(teacherId)}`
}

export function isSuperAdminTeacherListPayload(payload, expected = {}) {
  const expectedView = expected.view ?? 'active'
  const expectedSearch = String(expected.search ?? '').trim()
  const expectedPage = normalizePage(expected.page ?? 1)
  const statuses = expectedView === 'archived'
    ? ['archived']
    : ['active', 'inactive']

  if (
    !['active', 'archived'].includes(expectedView)
    || !hasExactKeys(payload, listFields)
    || !Array.isArray(payload.data)
    || payload.data.length > pageSize
    || !hasExactKeys(payload.pagination, paginationFields)
    || !Number.isSafeInteger(payload.pagination.page)
    || payload.pagination.page !== expectedPage
    || payload.pagination.pageSize !== pageSize
    || payload.pagination.hasPrevious !== (expectedPage > 1)
    || typeof payload.pagination.hasNext !== 'boolean'
    || (payload.pagination.hasNext && payload.data.length !== pageSize)
    || payload.search !== expectedSearch
    || payload.view !== expectedView
  ) {
    return false
  }

  return payload.data.every((row) => isValidTeacherRow(row, statuses))
}

export function isSuperAdminTeacherDetailPayload(payload, teacherId) {
  return (
    typeof teacherId === 'string'
    && uuidPattern.test(teacherId)
    && hasExactKeys(payload, ['data'])
    && isValidTeacherRow(payload.data, ['active', 'inactive', 'archived'])
    && payload.data.id.toLowerCase() === teacherId.toLowerCase()
  )
}

export async function loadSuperAdminTeacherRecords(
  parameters,
  request = requestJson,
) {
  const view = parameters?.view ?? 'active'
  const search = String(parameters?.search ?? '').trim()
  const page = normalizePage(parameters?.page ?? 1)
  const payload = await request(
    buildSuperAdminTeachersUrl({ view, search, page }),
  )
  if (!isSuperAdminTeacherListPayload(payload, { view, search, page })) {
    throw new Error('Teacher records are unavailable.')
  }
  return payload
}

export async function loadSuperAdminTeacherRecord(
  teacherId,
  request = requestJson,
) {
  const payload = await request(buildSuperAdminTeacherDetailUrl(teacherId))
  if (!isSuperAdminTeacherDetailPayload(payload, teacherId)) {
    throw new Error('Teacher details are unavailable.')
  }
  return payload
}

export function getTeacherName(teacher) {
  return [
    teacher.first_name,
    teacher.middle_name,
    teacher.surname,
  ].filter(Boolean).join(' ')
}

export function filterTeachers(teachers, search) {
  const query = String(search ?? '').trim().toLocaleLowerCase()
  if (!query) return teachers

  return teachers.filter((teacher) => {
    const values = {
      ...teacher,
      name: getTeacherName(teacher),
    }
    const recordText = searchableFields
      .map((field) => String(values[field] ?? ''))
      .join(' ')
      .toLocaleLowerCase()
    return query.split(/\s+/).every((word) => recordText.includes(word))
  })
}
