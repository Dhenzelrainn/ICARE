import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import path from 'node:path'
import test from 'node:test'
import { createElement } from 'react'
import { fileURLToPath } from 'node:url'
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
const { default: AdminReadUnavailable } = await viteServer.ssrLoadModule(
  '/src/pages/admin/unavailable/AdminReadUnavailable.jsx',
)
const componentSource = await readFile(
  new URL('./AdminReadUnavailable.jsx', import.meta.url),
  'utf8',
)

test.after(async () => viteServer.close())

function renderPage(view) {
  return renderToStaticMarkup(
    createElement(AdminReadUnavailable, {
      route: { view },
    }),
  )
}

test('Student Accounts keeps its approved unavailable message and return link', () => {
  const markup = renderPage('studentAccounts')

  assert.match(markup, /<h1[^>]*>This page is unavailable<\/h1>/)
  assert.match(
    markup,
    /Student account lists are not available in the approved read scope\./,
  )
  assert.match(markup, /href="\/admin_students">Return to students<\/a>/)
  assert.match(markup, /role="alert"/)
})

test('Enrollment list keeps its unavailable state without actions', () => {
  const markup = renderPage('enrollment')

  assert.match(markup, /Enrollment records are not part of the approved data model\./)
  assert.match(markup, /href="\/admin_students">Return to students<\/a>/)
  assert.doesNotMatch(markup, /<form|<button|<input/)
})

test('Enrollment details retain their distinct unavailable message', () => {
  const markup = renderPage('enrollmentDetail')

  assert.match(markup, /Enrollment details are not part of the approved data model\./)
  assert.match(markup, /href="\/admin_students">Return to students<\/a>/)
  assert.doesNotMatch(markup, /<form|<button|<input/)
})

test('Reports keeps its approved unavailable message without attachment links', () => {
  const markup = renderPage('reports')

  assert.match(
    markup,
    /Report records and attachment access are not part of the approved read scope\./,
  )
  assert.doesNotMatch(markup, /<form|<button|<input|href="\/static\//)
})

test('unavailable Admin pages make no data request', () => {
  assert.doesNotMatch(
    componentSource,
    /\b(fetch|requestJson|XMLHttpRequest)\b/,
  )
})
