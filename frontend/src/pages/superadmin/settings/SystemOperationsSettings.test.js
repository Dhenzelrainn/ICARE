import assert from 'node:assert/strict'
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
const { SystemOperationsSettingsSection } = await viteServer.ssrLoadModule(
  '/src/pages/superadmin/settings/SystemOperationsSettings.jsx',
)

test.after(async () => viteServer.close())

test('groups maintenance under the System Operations heading', () => {
  const markup = renderToStaticMarkup(createElement(SystemOperationsSettingsSection))

  assert.match(markup, /id="system-operations"/)
  assert.match(markup, /<h2[^>]*>System Operations<\/h2>/)
  assert.match(markup, /<h3[^>]*>Maintenance mode<\/h3>/)
  assert.match(markup, /<h3[^>]*>Privacy Notice<\/h3>/)
})

test('the public notice link sits under the Privacy Notice description and keeps the editor open', () => {
  const markup = renderToStaticMarkup(createElement(SystemOperationsSettingsSection))

  assert.match(markup, /every portal can read\.<a class="settings-notice-link" href="\/privacy-notice" target="_blank" rel="noopener">Privacy Notice<\/a>/)
})
