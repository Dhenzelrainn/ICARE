import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import test from 'node:test'

import {
  getActivityLogs,
  getLatestAnnouncements,
  getMaintenanceStatus,
  getSuperAdminDashboard,
} from './superAdminDashboard.js'

const totals = () => ({
  metrics: { admins: 1, teachers: 1, students: 0, activities: 0 },
  enrollmentHistory: ['Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
    .map((month) => ({ month: `${month} 2026`, count: 0 })),
  attendance: { present: 0, absent: 0 },
  classCounts: [{ class: 'Section / Batch', count: 0 }],
  helpReports: { new: 0, inReview: 0 },
  activeUsers: 1,
  schoolYear: { name: 'SY 2026', classes: 2 },
  recentActivity: [{ kind: 'teacher', occurred_at: '2026-12-04T10:00:00+00:00' }],
})

test('totals load from the dashboard endpoint and keep zeros', async () => {
  const paths = []
  const data = await getSuperAdminDashboard(async (path) => {
    paths.push(path)
    return { data: totals() }
  })

  assert.deepEqual(paths, ['/api/superadmin/dashboard'])
  assert.deepEqual(data, totals())
})

test('a malformed totals response is an error, never zeros', async () => {
  const broken = [
    (data) => delete data.attendance,
    (data) => { data.metrics.admins = -1 },
    (data) => delete data.metrics.students,
    (data) => data.enrollmentHistory.pop(),
    (data) => { data.classCounts = null },
    (data) => delete data.helpReports,
    (data) => { data.schoolYear = {} },
    (data) => { data.recentActivity[0].kind = 'login' },
  ]

  for (const mutate of broken) {
    const data = totals()
    mutate(data)
    await assert.rejects(getSuperAdminDashboard(async () => ({ data })))
  }
})

test('announcements keep title and publish time of the latest published', async () => {
  const paths = []
  const rows = await getLatestAnnouncements(async (path) => {
    paths.push(path)
    return { data: { announcements: [{ id: 'a', title: 'Fiesta', body: 'x', published_at: '2026-12-04T01:00:00+00:00' }] } }
  })

  assert.deepEqual(paths, ['/api/superadmin/announcements?status=published&limit=3'])
  assert.equal(rows[0].title, 'Fiesta')
  assert.ok(rows[0].time)
  await assert.rejects(getLatestAnnouncements(async () => ({ data: {} })))
})

test('maintenance status is described, and a bad response is an error', async () => {
  const off = { state: 'off', window: null, timezone: 'Asia/Manila', revision: 1 }
  assert.equal(await getMaintenanceStatus(async () => ({ data: off })), 'Off')
  await assert.rejects(getMaintenanceStatus(async () => ({ data: {} })))
})

test('activity logs map the latest entries to readable rows', async () => {
  const paths = []
  const rows = await getActivityLogs(async (path) => {
    paths.push(path)
    return {
      data: {
        events: [
          { kind: 'session.login', source: 'session', actor_name: 'ana', occurred_at: '2026-12-04T01:00:00+00:00' },
          { kind: 'session.revoked', source: 'session', actor_name: 'root', target_name: 'ana', occurred_at: '2026-12-04T00:00:00+00:00' },
          { kind: 'settings.changed', source: 'settings', actor_name: 'root', summary: 'Maintenance window changed', occurred_at: '2026-12-03T00:00:00+00:00' },
        ],
        next_cursor: null,
      },
    }
  })

  assert.deepEqual(paths, ['/api/superadmin/activity?limit=5'])
  assert.deepEqual(
    rows.map(({ kind, label, details }) => [kind, label, details]),
    [
      ['session.login', 'ana', 'Logged in'],
      ['session.revoked', 'root', 'Ended a session for ana'],
      ['settings.changed', 'root', 'Maintenance window changed'],
    ],
  )
  assert.ok(rows.every((row) => typeof row.time === 'string' && row.time))
  await assert.rejects(getActivityLogs(async () => ({ data: {} })))
})

test('dashboard page uses live empty states instead of unavailable placeholders', async () => {
  const source = await readFile(
    new URL('../../../pages/superadmin/dashboard/SuperAdminDashboard.jsx', import.meta.url),
    'utf8',
  )

  assert.match(source, /No scores yet\./)
  assert.match(source, /No classes yet\./)
  assert.doesNotMatch(source, /pending review of Super Admin read/)
  assert.doesNotMatch(source, /appears? only in the local preview/)
})
