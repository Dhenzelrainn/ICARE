import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import test from 'node:test'
import path from 'node:path'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { fileURLToPath } from 'node:url'
import { createServer } from 'vite'

const frontendRoot = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  '../../../..',
)
const viteServer = await createServer({
  root: frontendRoot,
  configFile: path.join(frontendRoot, 'vite.config.js'),
  logLevel: 'silent',
  server: { middlewareMode: true },
})
const { default: SuperAdminActivityLog } = await viteServer.ssrLoadModule(
  '/src/pages/superadmin/activity-log/SuperAdminActivityLog.jsx',
)
const { filterActivityEvents } = await viteServer.ssrLoadModule(
  '/src/features/superadmin/activity-log/activityLog.js',
)
const { getActivityDetailsPath } = await viteServer.ssrLoadModule(
  '/src/features/superadmin/activity-log/activityLog.js',
)
const pageSource = await readFile(
  new URL('./SuperAdminActivityLog.jsx', import.meta.url),
  'utf8',
)
const styles = await readFile(
  new URL('./SuperAdminActivityLog.css', import.meta.url),
  'utf8',
)

test.after(async () => viteServer.close())

test('Activity log loading state uses the shared shadcn card structure', () => {
  const markup = renderToStaticMarkup(createElement(SuperAdminActivityLog))

  assert.match(markup, /data-slot="card"/)
  assert.match(markup, /data-slot="card-content"/)
  assert.match(markup, /Loading activity/)
})

test('activity table and login details keep their alignment and compact layout rules', () => {
  assert.match(pageSource, /className="activity-log-table"/)
  assert.match(pageSource, /className="activity-log-actions-head text-right"/)
  assert.match(pageSource, /className="activity-log-actions-cell text-right"/)
  assert.match(pageSource, /className="activity-log-details-dialog/)
  assert.match(pageSource, /className="activity-log-dialog-footer p-3"/)
  assert.match(
    pageSource,
    /variant="default"\s+className="min-h-11 cursor-pointer activity-log-view-button"/,
  )
  assert.match(pageSource, /className="activity-log-filter"/)
  assert.match(pageSource, /<ActivityDetails\s+event=\{event\}/)
  assert.match(pageSource, /logoutReasonNames\[data\.logout_reason\]/)
  assert.match(pageSource, /Sign-in channel/)
  assert.match(pageSource, /Operating system/)
  assert.match(pageSource, /Severity/)
  assert.match(
    styles,
    /\.activity-log-table\s*\{[^}]*min-width:\s*58rem;[^}]*table-layout:\s*fixed;/,
  )
  assert.match(
    styles,
    /\.activity-log-table\s*:is\(th,\s*td\)\s*\{[^}]*text-align:\s*left;/,
  )
  assert.match(
    styles,
    /\.activity-log-table\s*:is\(\.activity-log-actions-head,\s*\.activity-log-actions-cell\)\s*\{[^}]*text-align:\s*right;/,
  )
  assert.match(
    styles,
    /\.activity-log-details-dialog\s*\{[^}]*max-height:\s*min\(calc\(100dvh - 2rem\),\s*48rem\);/,
  )
  assert.match(
    styles,
    /\.activity-log-dialog-footer\s*\{[^}]*flex-direction:\s*row;[^}]*justify-content:\s*flex-end;/,
  )
  assert.match(styles, /\.activity-log-details-grid\s*\{/)
  assert.match(styles, /\.activity-log-filter\s*\{[^}]*justify-content:\s*flex-end;/)
  assert.match(
    styles.replace(/\s+/g, ' '),
    /\.activity-log-pagination \[data-slot="button"\]:disabled\s*\{[^}]*cursor:\s*not-allowed;/,
  )
  assert.match(
    styles.replace(/\s+/g, ' '),
    /\.activity-log-table \.activity-log-view-button\s*\{[^}]*border-radius:\s*8px !important;[^}]*background-color:\s*var\(--color-primary\) !important;/,
  )
})

test('activity role filtering keeps all roles or narrows to the selected role', () => {
  const events = [
    { id: 'admin', actor_role: 'Admin' },
    { id: 'teacher', actor_role: 'Teacher' },
    { id: 'student', actor_role: 'Student' },
    { id: 'superadmin', actor_role: 'SuperAdmin' },
  ]

  assert.deepEqual(filterActivityEvents(events, 'all'), events)
  assert.deepEqual(filterActivityEvents(events, 'Admin'), [events[0]])
  assert.deepEqual(filterActivityEvents(events, 'Teacher'), [events[1]])
  assert.deepEqual(filterActivityEvents(events, 'Student'), [events[2]])
})

test('role filter and eligible session action live in activity details flow', () => {
  const activityDetailsSource = pageSource.split('function ActivityDetails', 2)[1]
    ?.split('export default function SuperAdminActivityLog', 1)[0]

  assert.match(pageSource, /aria-label="Filter activity by role"/)
  assert.match(pageSource, /SelectItem value="Admin"/)
  assert.match(pageSource, /SelectItem value="Teacher"/)
  assert.match(pageSource, /SelectItem value="Student">Students/)
  assert.doesNotMatch(pageSource, /SelectItem value="SuperAdmin"/)
  assert.match(pageSource, /IP address/)
  assert.match(pageSource, /Browser/)
  assert.match(pageSource, /Device \/ platform/)
  assert.match(pageSource, /Sign-in channel/)
  assert.match(pageSource, /Operating system/)
  assert.match(pageSource, /Severity/)
  assert.match(
    activityDetailsSource,
    /event\.kind === 'session\.login'[\s\S]*?event\.can_revoke/,
  )
  assert.match(activityDetailsSource, /Log out session/)
  assert.match(activityDetailsSource, /method:\s*'POST'/)
  assert.match(activityDetailsSource, /csrf_token: csrf/)
  assert.match(pageSource, /<ActivityDetails\s+event=\{event\}\s+onRevoke=/)
  assert.doesNotMatch(pageSource, /event\.kind === 'session\.login'\s*&&\s*\(\s*<ActivityDetails/)
})

test('activity list supports source-aware paging and keeps session actions scoped', () => {
  assert.match(pageSource, /data\.events/)
  assert.match(pageSource, /data\.next_cursor/)
  assert.match(pageSource, /Load older activity/)
  assert.match(pageSource, /event\.source === 'settings'[\s\S]*?event\.summary/)
  assert.match(
    pageSource,
    /event\.source === 'session'[\s\S]*?event\.can_revoke/,
  )
  assert.match(
    pageSource,
    /data\.source === 'settings'[\s\S]*?setting_label[\s\S]*?before_value[\s\S]*?after_value/,
  )
  assert.match(
    pageSource,
    /No activity recorded yet\. New sign-ins or Settings changes will\s+appear here\./,
  )
})

test('activity detail requests use a source-specific route', () => {
  const id = '123e4567-e89b-12d3-a456-426614174000'

  assert.equal(
    getActivityDetailsPath({ id, source: 'session' }),
    `/api/superadmin/activity/${id}`,
  )
  assert.equal(
    getActivityDetailsPath({ id, source: 'settings' }),
    `/api/superadmin/activity/settings/${id}`,
  )
})
