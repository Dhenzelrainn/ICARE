const studentFields = ['id', 'first_name', 'last_name', 'created_at']
const studentIdPattern =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i

function hasExactKeys(value, fields) {
  return (
    value !== null
    && typeof value === 'object'
    && !Array.isArray(value)
    && Object.keys(value).length === fields.length
    && fields.every((field) => Object.hasOwn(value, field))
  )
}

function isAdminStudentRecord(value) {
  return (
    hasExactKeys(value, studentFields)
    && typeof value.id === 'string'
    && studentIdPattern.test(value.id)
    && typeof value.first_name === 'string'
    && value.first_name.trim().length > 0
    && typeof value.last_name === 'string'
    && value.last_name.trim().length > 0
    && typeof value.created_at === 'string'
    && value.created_at.trim().length > 0
  )
}

export function buildAdminStudentsUrl(search) {
  const parameters = new URLSearchParams()
  const query = String(search ?? '').trim()
  if (query) parameters.set('search', query)

  const encodedQuery = parameters.toString()
  return `/api/admin/students${encodedQuery ? `?${encodedQuery}` : ''}`
}

export function isAdminStudentsPayload(payload, expectedSearch) {
  return (
    hasExactKeys(payload, ['data', 'search'])
    && Array.isArray(payload.data)
    && typeof payload.search === 'string'
    && (
      expectedSearch === undefined
      || payload.search === expectedSearch
    )
    && payload.data.every(isAdminStudentRecord)
  )
}

export function isAdminStudentPayload(payload) {
  return (
    hasExactKeys(payload, ['data'])
    && isAdminStudentRecord(payload.data)
  )
}

export function getAdminStudentName(student) {
  return [student.first_name, student.last_name]
    .map((part) => String(part ?? '').trim())
    .filter(Boolean)
    .join(' ')
}

export function formatAdminStudentDate(value, longMonth = false) {
  const text = String(value ?? '')
  const datePart = text.slice(0, 10)
  if (!/^\d{4}-\d{2}-\d{2}$/.test(datePart)) return text

  const [year, month, day] = datePart.split('-').map(Number)
  const date = new Date(Date.UTC(year, month - 1, day))
  if (
    date.getUTCFullYear() !== year
    || date.getUTCMonth() !== month - 1
    || date.getUTCDate() !== day
  ) {
    return text
  }

  return new Intl.DateTimeFormat('en-US', {
    year: 'numeric',
    month: longMonth ? 'long' : 'short',
    day: 'numeric',
    timeZone: 'UTC',
  }).format(date)
}
