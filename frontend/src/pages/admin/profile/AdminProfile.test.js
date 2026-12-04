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
const { AdminProfileView } = await viteServer.ssrLoadModule(
  '/src/pages/admin/profile/AdminProfile.jsx',
)
const appSource = await readFile(new URL('../../../App.jsx', import.meta.url), 'utf8')
const profileSource = await readFile(
  new URL('./AdminProfile.jsx', import.meta.url),
  'utf8',
)

test.after(async () => viteServer.close())

function renderProfileView(props) {
  return renderToStaticMarkup(createElement(AdminProfileView, props))
}

test('Admin profile route loads the page and labels its loading state', () => {
  assert.match(
    appSource,
    /adminProfile: lazy\(\(\) => import\('\.\/pages\/admin\/profile\/AdminProfile\.jsx'\)\)/,
  )
  assert.match(appSource, /adminProfile: 'Loading Admin profile\.'/)
  assert.match(profileSource, /requestJson\('\/api\/admin\/profile'/)
  assert.match(
    renderProfileView({ state: 'loading' }),
    /role="status"[^>]*aria-busy="true"/,
  )
})

test('Admin profile shows only the three approved fields', () => {
  const markup = renderProfileView({
    state: 'loaded',
    profile: {
      username: 'admin.one',
      role: 'Admin',
      status: 'Active',
    },
  })

  assert.doesNotMatch(markup, /portal-page-kicker/)

  for (const value of [
    'My profile',
    'Account details',
    'Username',
    'admin.one',
    'Role',
    'Admin',
    'Account status',
    'Active',
  ]) {
    assert.ok(markup.includes(value), `Expected profile to include ${value}`)
  }
  assert.doesNotMatch(markup, /<form|<button|Edit|email|mobile|address|<img/i)
})

test('Admin profile reports unavailable data without exposing request details', () => {
  const markup = renderProfileView({
    state: 'error',
    error: 'private provider failure',
  })

  assert.match(markup, /role="alert"/)
  assert.match(markup, /Profile unavailable/)
  assert.match(markup, /Refresh the page to try again/)
  assert.doesNotMatch(markup, /private provider failure/)
})
