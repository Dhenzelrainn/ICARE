import { requestJson } from '../../../lib/api.js'

const notificationsPath = '/api/superadmin/notifications'
const notificationEventKey = 'settings_audit_retention_changed'
const notificationIdPattern =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i
const notificationFields = [
  'id',
  'event_key',
  'summary',
  'created_at',
  'effective_at',
  'read_at',
]

function isRecord(value) {
  return Boolean(value) && typeof value === 'object' && !Array.isArray(value)
}

function isTimestamp(value, nullable = false) {
  return (nullable && value === null)
    || (typeof value === 'string' && Number.isFinite(Date.parse(value)))
}

function hasExactKeys(value, keys) {
  return isRecord(value)
    && Object.keys(value).length === keys.length
    && keys.every((key) => Object.hasOwn(value, key))
}

function invalidResponse() {
  return new Error('The notification response is invalid.')
}

function parseNotificationPage(response) {
  const data = response?.data
  if (
    !hasExactKeys(data, ['items', 'next_cursor', 'unread_count'])
    || !Array.isArray(data.items)
    || data.items.length > 20
    || !Number.isSafeInteger(data.unread_count)
    || data.unread_count < 0
    || (
      data.next_cursor !== null
      && (
        typeof data.next_cursor !== 'string'
        || data.next_cursor.length === 0
        || data.next_cursor.length > 512
      )
    )
  ) {
    throw invalidResponse()
  }

  const items = data.items.map((item) => {
    if (
      !hasExactKeys(item, notificationFields)
      || typeof item.id !== 'string'
      || !notificationIdPattern.test(item.id)
      || item.event_key !== notificationEventKey
      || typeof item.summary !== 'string'
      || !item.summary
      || !isTimestamp(item.created_at)
      || !isTimestamp(item.effective_at, true)
      || !isTimestamp(item.read_at, true)
    ) {
      throw invalidResponse()
    }

    return item
  })

  return {
    items,
    next_cursor: data.next_cursor,
    unread_count: data.unread_count,
  }
}

export async function getSuperAdminNotifications(
  cursor = null,
  sendRequest = requestJson,
) {
  if (
    cursor !== null
    && (typeof cursor !== 'string' || cursor.length === 0 || cursor.length > 512)
  ) {
    throw new Error('The notification request is invalid.')
  }

  const path = cursor === null
    ? notificationsPath
    : `${notificationsPath}?cursor=${encodeURIComponent(cursor)}`
  const response = await sendRequest(path, { method: 'GET' })
  return parseNotificationPage(response)
}

export async function markSuperAdminNotificationRead(
  notificationId,
  csrfToken,
  sendRequest = requestJson,
) {
  if (
    typeof notificationId !== 'string'
    || !notificationIdPattern.test(notificationId)
    || typeof csrfToken !== 'string'
    || !csrfToken
  ) {
    throw new Error('The notification request is invalid.')
  }

  const response = await sendRequest(
    `${notificationsPath}/${encodeURIComponent(notificationId)}`,
    {
      method: 'PATCH',
      headers: {
        'Content-Type': 'application/json',
        'X-CSRF-Token': csrfToken,
      },
      body: JSON.stringify({ read: true }),
    },
  )
  const data = response?.data
  if (
    !hasExactKeys(data, ['id', 'read_at'])
    || data.id !== notificationId
    || !isTimestamp(data.read_at)
  ) {
    throw invalidResponse()
  }

  return data
}
