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
const { StudentDirectoryView, StudentDetailView } =
  await viteServer.ssrLoadModule('/src/components/admin/students/AdminStudentRecords.jsx')
const appSource = await readFile(new URL('../../../App.jsx', import.meta.url), 'utf8')
const pageSource = await readFile(
  new URL('./AdminStudents.jsx', import.meta.url),
  'utf8',
)

test.after(async () => viteServer.close())

const student = {
  id: '00112233-4455-4677-8899-aabbccddeeff',
  first_name: 'Ava',
  last_name: 'Reyes',
  created_at: '2026-10-01T08:30:00+00:00',
}

function renderDirectory(props) {
  return renderToStaticMarkup(createElement(StudentDirectoryView, props))
}

function renderDetail(props) {
  return renderToStaticMarkup(createElement(StudentDetailView, props))
}

test('Admin student routes load the API-backed list and detail views', () => {
  assert.match(
    appSource,
    /adminStudents: lazy\(\(\) => import\('\.\/pages\/admin\/students\/AdminStudents\.jsx'\)\)/,
  )
  assert.match(
    appSource,
    /adminStudentDetail: lazy\(\(\) => import\('\.\/pages\/admin\/students\/AdminStudents\.jsx'\)\)/,
  )
  assert.match(appSource, /adminStudents: 'Loading student records\.'/)
  assert.match(appSource, /adminStudentDetail: 'Loading student details\.'/)
  assert.match(pageSource, /requestJson\(requestUrl, \{\s*signal:/)
  assert.match(
    pageSource,
    /\/api\/admin\/students\/\$\{encodeURIComponent\(studentId\)\}/,
  )
  assert.match(
    pageSource,
    /state: error\.status === 404 \? 'notFound' : 'error'/,
  )
  assert.match(pageSource, /window\.history\.pushState/)
  assert.match(pageSource, /window\.addEventListener\('popstate'/)
})

test('Admin student directory identifies loading, error, and empty states', () => {
  assert.match(
    renderDirectory({ state: 'loading', records: [], search: '' }),
    /role="status"[^>]*aria-busy="true"[\s\S]*Loading student records/,
  )

  const errorMarkup = renderDirectory({
    state: 'error',
    records: [],
    search: '',
  })
  assert.match(errorMarkup, /role="alert"/)
  assert.match(errorMarkup, /Student list unavailable/)
  assert.doesNotMatch(errorMarkup, /private provider failure/)

  const emptyMarkup = renderDirectory({
    state: 'loaded',
    records: [],
    search: '',
  })
  assert.match(emptyMarkup, /No student records/)

  const noMatchMarkup = renderDirectory({
    state: 'loaded',
    records: [],
    search: 'Noah',
  })
  assert.match(noMatchMarkup, /No matching students/)
  assert.match(noMatchMarkup, /Clear search/)
})

test('Admin student directory renders approved fields and real detail links', () => {
  const markup = renderDirectory({
    state: 'loaded',
    records: [student],
    search: '',
  })

  for (const value of [
    'Search students',
    'Student records',
    student.id,
    'Ava Reyes',
    'Oct 1, 2026',
    'View student',
  ]) {
    assert.ok(markup.includes(value), `Expected the directory to include ${value}`)
  }
  assert.match(markup, new RegExp(`/view_admin_student/${student.id}`))
  assert.doesNotMatch(markup, /Edit student|Archive student|Delete student/)
})

test('Admin student detail exposes approved fields and states without writes', () => {
  const markup = renderDetail({ state: 'loaded', student })

  for (const value of [
    'Student details',
    'Back to students',
    'Student record',
    student.id,
    'Ava Reyes',
    'October 1, 2026',
  ]) {
    assert.ok(markup.includes(value), `Expected details to include ${value}`)
  }
  assert.match(markup, /href="\/admin_students"/)
  assert.doesNotMatch(markup, /<form|<button|Edit student|Delete student/)

  const notFoundMarkup = renderDetail({ state: 'notFound' })
  assert.match(notFoundMarkup, /Student not found/)

  const errorMarkup = renderDetail({
    state: 'error',
    error: 'private provider failure',
  })
  assert.match(errorMarkup, /role="alert"/)
  assert.match(errorMarkup, /Student details unavailable/)
  assert.doesNotMatch(errorMarkup, /private provider failure/)
})

test('Student Records shows the Students tabs and an inline clear only with text', () => {
  const empty = renderDirectory({ state: 'loaded', records: [], search: '', searchInput: '' })
  assert.match(empty, /href="\/admin_students" aria-current="page"/)
  assert.match(empty, /href="\/admin_students_accounts"/)
  assert.doesNotMatch(empty, /aria-label="Clear search"/)

  const typed = renderDirectory({ state: 'loaded', records: [student], search: '', searchInput: 'Ava' })
  assert.match(typed, /<button[^>]*aria-label="Clear search"/)
})
