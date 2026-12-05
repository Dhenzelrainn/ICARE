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
const { default: AdminDashboard } = await viteServer.ssrLoadModule(
  '/src/pages/admin/dashboard/AdminDashboard.jsx',
)
const { default: AdminActivities } = await viteServer.ssrLoadModule(
  '/src/pages/admin/activities/AdminActivities.jsx',
)
const appSource = await readFile(new URL('../../../App.jsx', import.meta.url), 'utf8')
const dashboardSource = await readFile(
  new URL('./AdminDashboard.jsx', import.meta.url),
  'utf8',
)
const activitiesSource = await readFile(
  new URL('../activities/AdminActivities.jsx', import.meta.url),
  'utf8',
)

test.after(async () => viteServer.close())

function renderPage(Page) {
  return renderToStaticMarkup(createElement(Page))
}

test('Admin static pages use the Admin shell and expose route loading labels', () => {
  assert.match(
    appSource,
    /adminDashboard: lazy\(\(\) => import\('\.\/pages\/admin\/dashboard\/AdminDashboard\.jsx'\)\)/,
  )
  assert.match(
    appSource,
    /adminActivities: lazy\(\(\) => import\('\.\/pages\/admin\/activities\/AdminActivities\.jsx'\)\)/,
  )
  assert.match(
    appSource,
    /const Shell = shellRole === 'admin'\s*\?\s*AdminShell\s*:\s*shellRole === 'teacher'\s*\?\s*TeacherShell\s*:\s*shellRole === 'student'\s*\?\s*StudentShell\s*:\s*shellRole === 'superadmin'\s*\?\s*SuperAdminShell/,
  )
  assert.match(
    appSource,
    /route\.role === 'portalAudience'\s*\?\s*getPortalShellRole\(document\.body\.className\)/,
  )
  assert.match(appSource, /classList\.toggle\('admin-portal', shellRole === 'admin'\)/)
  assert.match(appSource, /classList\.toggle\('superadmin-portal', shellRole === 'superadmin'\)/)
  assert.match(appSource, /adminDashboard: 'Loading Admin dashboard\.'/)
  assert.match(appSource, /adminActivities: 'Loading activity history\.'/)
  assert.match(appSource, /className="role-page-loading"/)
})

test('Admin dashboard presents unavailable counts without fabricated data', () => {
  const markup = renderPage(AdminDashboard)

  assert.match(markup, /<h1[^>]*>Admin Dashboard<\/h1>/)
  assert.match(
    markup,
    /<header class="page-header portal-page-heading admin-dashboard-heading">[\s\S]*?<a class="admin-dashboard-account" href="\/admin\/profile">/,
  )
  assert.doesNotMatch(markup, /View Admin profile/)
  assert.match(
    markup,
    /class="admin-dashboard-account__avatar" aria-hidden="true"><svg[^>]*aria-hidden="true"/,
  )
  assert.match(markup, /admin-dashboard-account__label">My profile<\/span>/)
  assert.match(markup, /role="status"/)
  assert.match(markup, /Dashboard counts are unavailable/)
  assert.match(markup, /approved Admin data does not include dashboard totals/)
  assert.doesNotMatch(markup, /<table|<form|<button|<img/)
  assert.doesNotMatch(dashboardSource, /\b(fetch|requestJson|XMLHttpRequest)\b/)
  assert.doesNotMatch(dashboardSource, /[—→]/)
})

test('Admin activities preserves the existing empty state without a data request', () => {
  const markup = renderPage(AdminActivities)

  assert.match(markup, /<h1[^>]*>Recent activity<\/h1>/)
  assert.match(markup, /Activity history is not available yet/)
  assert.match(markup, /No activity records are available to display in this view/)
  assert.match(markup, /role="status"/)
  assert.doesNotMatch(markup, /<table|<form|<button|<input|<svg|<img/)
  assert.doesNotMatch(activitiesSource, /\b(fetch|requestJson|XMLHttpRequest)\b/)
  assert.doesNotMatch(activitiesSource, /[—→]/)
})
