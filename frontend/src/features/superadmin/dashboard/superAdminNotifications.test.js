import assert from 'node:assert/strict'
import test from 'node:test'
import {
  getSuperAdminNotifications,
  markSuperAdminNotificationRead,
} from './superAdminNotifications.js'

const notification = {
  id: '11111111-1111-4111-8111-111111111111',
  event_key: 'settings_audit_retention_changed',
  summary: 'Audit retention is scheduled to change.',
  created_at: '2026-12-03T12:00:00Z',
  effective_at: '2026-12-10T12:00:00Z',
  read_at: null,
}

function notificationPage(overrides = {}) {
  return {
    data: {
      items: [notification],
      next_cursor: null,
      unread_count: 1,
      ...overrides,
    },
  }
}

test('loads the first notification page without adding a cursor', async () => {
  let request
  const sendRequest = async (...args) => {
    request = args
    return notificationPage()
  }

  const page = await getSuperAdminNotifications(null, sendRequest)

  assert.deepEqual(request, [
    '/api/superadmin/notifications',
    { method: 'GET' },
  ])
  assert.deepEqual(page, {
    items: [notification],
    next_cursor: null,
    unread_count: 1,
  })
})

test('continues a notification page with its opaque cursor', async () => {
  let request
  const sendRequest = async (...args) => {
    request = args
    return notificationPage({ items: [], next_cursor: null, unread_count: 1 })
  }

  await getSuperAdminNotifications('v1.cursor+with/slash', sendRequest)

  assert.equal(
    request[0],
    '/api/superadmin/notifications?cursor=v1.cursor%2Bwith%2Fslash',
  )
})

test('marks an unread notification read using the CSRF header', async () => {
  let request
  const sendRequest = async (...args) => {
    request = args
    return {
      data: {
        id: notification.id,
        read_at: '2026-12-03T12:05:00Z',
      },
    }
  }

  const result = await markSuperAdminNotificationRead(
    notification.id,
    'csrf-token',
    sendRequest,
  )

  assert.deepEqual(request, [
    `/api/superadmin/notifications/${notification.id}`,
    {
      method: 'PATCH',
      headers: {
        'Content-Type': 'application/json',
        'X-CSRF-Token': 'csrf-token',
      },
      body: JSON.stringify({ read: true }),
    },
  ])
  assert.deepEqual(result, {
    id: notification.id,
    read_at: '2026-12-03T12:05:00Z',
  })
})

test('rejects notification pages outside the exact API contract', async () => {
  await assert.rejects(
    getSuperAdminNotifications(null, async () =>
      notificationPage({ items: [notification], unexpected: true })),
    /notification response is invalid/i,
  )
  await assert.rejects(
    getSuperAdminNotifications(null, async () =>
      notificationPage({ unread_count: -1 })),
    /notification response is invalid/i,
  )
  await assert.rejects(
    getSuperAdminNotifications(null, async () =>
      notificationPage({ next_cursor: 42 })),
    /notification response is invalid/i,
  )
})

test('rejects malformed mark-read responses', async () => {
  await assert.rejects(
    markSuperAdminNotificationRead(
      notification.id,
      'csrf-token',
      async () => ({ data: { id: notification.id, read_at: null } }),
    ),
    /notification response is invalid/i,
  )
})

test('does not send a mark-read request without a notification id or CSRF token', async () => {
  let requestCount = 0
  const sendRequest = async () => {
    requestCount += 1
    return { data: { id: notification.id, read_at: '2026-12-03T12:05:00Z' } }
  }

  await assert.rejects(
    markSuperAdminNotificationRead('', 'csrf-token', sendRequest),
    /notification request is invalid/i,
  )
  await assert.rejects(
    markSuperAdminNotificationRead(notification.id, '', sendRequest),
    /notification request is invalid/i,
  )
  assert.equal(requestCount, 0)
})
