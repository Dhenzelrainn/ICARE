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
const { default: MaintenanceModePage } = await viteServer.ssrLoadModule(
  '/src/pages/shared/MaintenanceModePage.jsx',
)
const appSource = await readFile(new URL('../../App.jsx', import.meta.url), 'utf8')

test.after(async () => viteServer.close())

const render = (props) => renderToStaticMarkup(
  createElement(MaintenanceModePage, props),
)

test('names the maintenance state and the expected end', () => {
  const markup = render({ endsAt: 'December 10, 2026, 10:00 PM (Asia/Manila)' })

  assert.match(markup, /<main/)
  assert.match(markup, /<h1[^>]*>ICARE is under maintenance<\/h1>/)
  assert.match(markup, /December 10, 2026, 10:00 PM \(Asia\/Manila\)/)
  assert.match(markup, /href="\/privacy-notice"/)
})

test('omits the end time when it is not known', () => {
  assert.doesNotMatch(render({}), /Expected to end/)
})

test('offers sign-out with a CSRF token only to a signed-in user', () => {
  assert.doesNotMatch(render({ signedIn: false }), /<form/)

  const markup = render({ signedIn: true, csrfToken: 'token-1' })
  assert.match(markup, /<form action="\/logout" method="post">/)
  assert.match(markup, /name="csrf_token" value="token-1"/)
})

test('App renders the server decision before any route or game', () => {
  const app = appSource.slice(appSource.indexOf('function App()'))
  const maintenance = app.indexOf("readPreviewData('maintenance')")

  assert.ok(maintenance > -1)
  assert.ok(maintenance < app.indexOf('getRoundRoute'))
  assert.ok(maintenance < app.indexOf('getGameMenu'))
})
