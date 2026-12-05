import assert from 'node:assert/strict'
import path from 'node:path'
import test from 'node:test'
import { fileURLToPath } from 'node:url'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { createServer } from 'vite'

const frontendRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../../..')
const viteServer = await createServer({
  root: frontendRoot,
  configFile: path.join(frontendRoot, 'vite.config.js'),
  logLevel: 'silent',
  server: { middlewareMode: true },
})
const page = await viteServer.ssrLoadModule('/src/pages/admin/enrollment/EnrollmentDocuments.jsx')

test.after(async () => viteServer.close())

const item = (code, state) => ({
  code, label: code, state, reason: null, files: [{ id: code, mime_type: 'image/png' }],
})

test('The heading counts accepted documents and returning stays folded', () => {
  const markup = renderToStaticMarkup(createElement(page.default, {
    application: {
      id: 'a1',
      status: 'Pending Review',
      documents: [item('one', 'accepted'), item('two', 'uploaded')],
    },
  })).replaceAll('<!-- -->', '')
  assert.match(markup, /1 of 2 accepted/)
  assert.match(markup, /<details[^>]*><summary[^>]*>Return file<span class="sr-only"> for one<\/span>/)
  assert.doesNotMatch(markup, /<details[^>]* open/)
})
