import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import path from 'node:path'
import test from 'node:test'
import { fileURLToPath } from 'node:url'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { createServer } from 'vite'

const frontendRoot = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  '../../..',
)
const viteServer = await createServer({
  root: frontendRoot,
  configFile: path.join(frontendRoot, 'vite.config.js'),
  logLevel: 'silent',
  server: { middlewareMode: true },
})
const { default: PrivacyNotice } = await viteServer.ssrLoadModule(
  '/src/pages/shared/PrivacyNotice.jsx',
)
const source = await readFile(new URL('./PrivacyNotice.jsx', import.meta.url), 'utf8')
const app = await readFile(new URL('../../App.jsx', import.meta.url), 'utf8')

test.after(async () => viteServer.close())

const render = (initialResult) => renderToStaticMarkup(
  createElement(PrivacyNotice, { initialResult }),
)

test('shows only the published text, as text', () => {
  const markup = render({
    state: 'ready',
    data: { version: 3, published_at: '2026-12-10T12:00:00+00:00', body: '<img src=x onerror=1>' },
  })

  assert.match(markup, /<h1[^>]*>Privacy Notice<\/h1>/)
  assert.match(markup, /Version 3, published December 10, 2026/)
  assert.match(markup, /&lt;img src=x onerror=1&gt;/)
  assert.doesNotMatch(markup, /<img src=x/)
})

test('explains loading, unpublished, and unavailable states', () => {
  assert.match(render(), /role="status"[^>]*>Loading the Privacy Notice/)
  assert.match(render({ state: 'unpublished' }), /has not been published yet/)

  const markup = render({ state: 'unavailable' })
  assert.match(markup, /could not be loaded/)
  assert.match(markup, />Try again</)
})

test('asks only the public endpoint and renders outside every role shell', () => {
  assert.match(source, /'\/api\/public\/privacy-notice'/)
  assert.doesNotMatch(source, /superadmin|RoleShell|csrf/i)
  assert.ok(app.indexOf("route.page === 'privacyNotice'") > 0)
  assert.ok(app.indexOf("route.page === 'privacyNotice'") < app.indexOf('<ApprovedPage'))
})
