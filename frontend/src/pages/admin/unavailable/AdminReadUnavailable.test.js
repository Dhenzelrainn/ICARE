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

test('unavailable Students views stay inside the Students tabs', () => {
  for (const [view, href, message] of [
    ['studentAccounts', '/admin_students_accounts', /Student account lists are not available/],
    ['archivedStudents', '/admin/archived_students', /archive status is not modeled/],
    ['graduatedStudents', '/admin_graduated_students', /Graduation status is not modeled/],
  ]) {
    const markup = renderPage(view)
    assert.match(markup, /<h1[^>]*>Students<\/h1>/)
    assert.match(markup, message)
    assert.match(markup, /role="alert"/)
    assert.match(markup, new RegExp(`href="${href}" aria-current="page"`))
    for (const tab of ['Student Records', 'Student Accounts', 'Archive', 'Graduated']) {
      assert.ok(markup.includes(`>${tab}</a>`), tab)
    }
    assert.doesNotMatch(markup, /<form|<button|<input/)
  }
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
