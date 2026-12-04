import assert from 'node:assert/strict'
import test from 'node:test'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import path from 'node:path'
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
const { default: AdminAccounts } = await viteServer.ssrLoadModule(
  '/src/pages/superadmin/accounts/AdminAccounts.jsx',
)

test.after(async () => viteServer.close())

function renderPage(route = {}) {
  const previousWindow = globalThis.window
  globalThis.window = {
    location: {
      href: 'http://localhost/super_admin/admins',
      pathname: '/super_admin/admins',
      search: '',
    },
    history: {
      replaceState() {},
    },
  }

  try {
    return renderToStaticMarkup(
      createElement(AdminAccounts, { route }),
    )
  } finally {
    if (previousWindow === undefined) delete globalThis.window
    else globalThis.window = previousWindow
  }
}

test('Admins page exposes registration as an in-page action', () => {
  const markup = renderPage()

  assert.match(markup, /<h1 id="adminAccountsTitle">Admin accounts<\/h1>/)
  assert.match(markup, /aria-controls="admin-registration-panel"/)
  assert.match(markup, /aria-expanded="false"/)
  assert.doesNotMatch(markup, /href="\/super_admin\/admins\/register"/)
})

test('the legacy registration route opens the preview inside Admins', () => {
  const markup = renderPage({ registrationOpen: true })

  assert.match(markup, /<h1 id="adminAccountsTitle">Admin accounts<\/h1>/)
  assert.match(markup, /id="admin-registration-panel"/)
  assert.match(markup, /<h2 id="registration-title">Register admin<\/h2>/)
  assert.match(markup, /Preview mode\. No account will be created\./)
  assert.match(markup, /aria-expanded="true"/)
  assert.doesNotMatch(markup, /href="\/super_admin\/admins\/register"/)
})
