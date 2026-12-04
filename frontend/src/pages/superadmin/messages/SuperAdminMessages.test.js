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
const { default: SuperAdminMessages } = await viteServer.ssrLoadModule(
  '/src/pages/superadmin/messages/SuperAdminMessages.jsx',
)

test.after(async () => viteServer.close())

test('Super Admin Messages route renders the Inbox, recipient search, and thread workspace', () => {
  const markup = renderToStaticMarkup(
    createElement(SuperAdminMessages),
  )

  assert.match(markup, /<h1[^>]*>Messages<\/h1>/)
  assert.match(markup, /Inbox/)
  assert.match(markup, /Archive/)
  assert.match(markup, /Search Inbox conversations/)
  assert.match(markup, /Search portal profiles/)
  assert.match(markup, /Loading Inbox conversations/)
  assert.match(markup, /Select a conversation/)
})
