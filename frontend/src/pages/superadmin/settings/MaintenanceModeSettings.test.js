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
  '../../../..',
)
const viteServer = await createServer({
  root: frontendRoot,
  configFile: path.join(frontendRoot, 'vite.config.js'),
  logLevel: 'silent',
  server: { middlewareMode: true },
})
const { MaintenanceModeSettings } = await viteServer.ssrLoadModule(
  '/src/pages/superadmin/settings/MaintenanceModeSettings.jsx',
)
const source = await readFile(
  new URL('./MaintenanceModeSettings.jsx', import.meta.url),
  'utf8',
)

test.after(async () => viteServer.close())

const window_ = {
  starts_at: '2099-12-10T12:00:00+00:00',
  ends_at: '2099-12-10T14:00:00+00:00',
}
const render = (initialResult) => renderToStaticMarkup(
  createElement(MaintenanceModeSettings, { initialResult }),
)
const ready = (state, window = window_) => render({
  state: 'ready',
  data: { state, window, timezone: 'Asia/Manila', revision: 1 },
})

test('announces loading and an unavailable store with a retry', () => {
  assert.match(render(), /role="status"[^>]*>Loading maintenance settings/)

  const markup = render({ state: 'unavailable', data: null })
  assert.match(markup, /Maintenance settings are unavailable/)
  assert.match(markup, />Try again</)
  assert.doesNotMatch(markup, /<form/)
})

test('off offers start now or a schedule with labelled Manila times', () => {
  const markup = ready('off', null)

  assert.match(markup, />Off</)
  assert.match(markup, /Start now/)
  assert.match(markup, /Schedule for later/)
  assert.match(markup, /<label[^>]*for="maintenance-starts"/)
  assert.match(markup, /<label[^>]*for="maintenance-ends"/)
  assert.match(markup, /type="datetime-local"/)
  assert.match(markup, /Asia\/Manila/)
  assert.doesNotMatch(markup, /Cancel scheduled window|End maintenance now/)
})

test('scheduled shows its times and can be edited or cancelled', () => {
  const markup = ready('scheduled')

  assert.match(markup, />Scheduled</)
  assert.match(markup, /December 10, 2099.*8:00\sPM/)
  assert.match(markup, /value="2099-12-10T20:00"/)
  assert.match(markup, /value="2099-12-10T22:00"/)
  assert.match(markup, />Cancel scheduled window</)
})

test('active can only be ended early', () => {
  const markup = ready('active')

  assert.match(markup, />Active</)
  assert.match(markup, /<button[^>]*audit-retention-primary-action[^>]*>End maintenance now</)
  assert.doesNotMatch(markup, /datetime-local|Save/)
})

test('every change confirms with a password and posts to the exact paths', () => {
  assert.match(source, /type="password"/)
  assert.match(source, /autoComplete="current-password"/)
  assert.match(source, /'\/api\/superadmin\/settings\/maintenance'/)
  assert.match(source, /\$\{maintenancePath\}\/cancel/)
  assert.match(source, /csrf_token|maintenanceFields/)
})
