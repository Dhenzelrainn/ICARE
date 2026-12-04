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
  const { default: AdminTeachers } = await viteServer.ssrLoadModule(
  '/src/pages/admin/teachers/AdminTeachers.jsx',
)
const appSource = await readFile(new URL('../../../App.jsx', import.meta.url), 'utf8')
const pageSource = await readFile(
  new URL('./AdminTeachers.jsx', import.meta.url),
  'utf8',
)
const styleSource = await readFile(
  new URL('./AdminTeachers.css', import.meta.url),
  'utf8',
)
test.after(async () => viteServer.close())

function renderPage(view, previewData = null, search = '') {
  const previousWindow = globalThis.window
  const path = view === 'archived'
    ? '/admin/archived_teachers'
    : view === 'detail'
      ? '/view_teacher/7'
      : '/admin_teachers'
  globalThis.window = {
    location: {
      href: `https://icare.test${path}${search}`,
      search,
    },
  }

  try {
    return renderToStaticMarkup(
      createElement(AdminTeachers, {
        previewData,
        route: { view, teacherId: view === 'detail' ? 7 : undefined },
      }),
    )
  } finally {
    if (previousWindow === undefined) delete globalThis.window
    else globalThis.window = previousWindow
  }
}

test('Admin teacher views are loaded inside the Admin shell', () => {
  assert.match(
    appSource,
    /adminTeachers: lazy\(\(\) => import\('\.\/pages\/admin\/teachers\/AdminTeachers\.jsx'\)\)/,
  )
  assert.match(appSource, /adminTeachers: 'Loading teacher records\.'/)
  assert.match(
    appSource,
    /const Shell = shellRole === 'admin'\s*\?\s*AdminShell\s*:\s*shellRole === 'teacher'\s*\?\s*TeacherShell\s*:\s*shellRole === 'student'\s*\?\s*StudentShell\s*:\s*shellRole === 'superadmin'\s*\?\s*SuperAdminShell/,
  )
})

test('Admin teacher views explain unavailable records without data requests', () => {
  for (const view of ['active', 'archived', 'detail']) {
    const markup = renderPage(view)
    assert.match(markup, /<h1[^>]*>[\s\S]+?<\/h1>/)
    assert.match(markup, /role="status"/)
    assert.match(
      markup,
      /(?:Archived )?teacher (?:records|details) are unavailable outside the local preview\./i,
    )
  }

  assert.doesNotMatch(pageSource, /\b(fetch|requestJson|XMLHttpRequest)\b/)
  assert.doesNotMatch(renderPage('active'), /<form|<button|<input/)
})

test('Admin teacher lists render only their allowlisted local preview fields', () => {
  const previewData = {
    page: 'admin-teachers',
    teachers: [{
      id: 7,
      first_name: 'Ana',
      surname: 'Santos',
      position: 'Lead Teacher',
      status: 'Active',
      plain_password: 'fixture-only-secret',
    }],
    archivedTeachers: [{
      id: 12,
      first_name: 'Luis',
      surname: 'Rivera',
      position: 'Teacher',
      status: 'Archived',
      plain_password: 'fixture-only-archived-secret',
    }],
  }
  const active = renderPage('active', previewData)
  const archived = renderPage('archived', previewData)

  assert.match(active, /Local preview data/)
  assert.match(active, /<th scope="col">ID<\/th>/)
  assert.match(active, /<th scope="col">Teacher name<\/th>/)
  assert.match(active, /<th scope="col">Position<\/th>/)
  assert.match(active, /<th scope="col">Status<\/th>/)
  assert.match(active, /Ana Santos/)
  assert.match(active, /Lead Teacher/)
  assert.match(active, />Active<\/span>/)
  assert.match(active, /data-slot="badge"/)
  assert.doesNotMatch(active, /fixture-only-secret|Edit|Delete|Restore/)
  assert.match(active, /href="\/view_teacher\/7"[^>]*aria-label="View Ana Santos profile"/)
  assert.match(active, />View profile<\/a>/)
  assert.doesNotMatch(active, /href="\/(?:edit_teacher|archive_teacher|delete_teacher)\//)

  assert.match(archived, /Local preview data/)
  assert.match(archived, /Luis Rivera/)
  assert.match(archived, /Teacher/)
  assert.doesNotMatch(archived, /<th scope="col">Status<\/th>/)
  assert.doesNotMatch(
    archived,
    /fixture-only-archived-secret|Edit|Delete|Restore|>Archive</,
  )
  assert.doesNotMatch(archived, /<form role="search"/)
})

test('Admin teacher preview data must match its page and empty lists are explicit', () => {
  const fixture = {
    id: 7,
    first_name: 'Ana',
    surname: 'Santos',
    position: 'Lead Teacher',
    status: 'Active',
  }
  const invalidPreview = renderPage('active', {
    page: 'another-page',
    teachers: [fixture],
  })
  const activeEmpty = renderPage('active', {
    page: 'admin-teachers',
    teachers: [],
  })
  const archivedEmpty = renderPage('archived', {
    page: 'admin-teachers',
    archivedTeachers: [],
  })

  assert.match(invalidPreview, /Teacher records are unavailable/)
  assert.doesNotMatch(invalidPreview, /Ana Santos/)
  assert.match(activeEmpty, /No teachers in this preview/)
  assert.match(archivedEmpty, /No archived teachers in this preview/)
})

test('Admin active teacher search is labeled, preview-only, and reads the URL query', () => {
  const previewData = {
    page: 'admin-teachers',
    teachers: [
      {
        id: 7,
        first_name: 'Ana',
        surname: 'Santos',
        position: 'Lead Teacher',
        status: 'Active',
      },
      {
        id: 12,
        first_name: 'Luis',
        surname: 'Rivera',
        position: 'Teacher',
        status: 'Active',
      },
    ],
  }
  const searchMarkup = renderPage(
    'active',
    previewData,
    '?search=%20ANA%20',
  )
  const noMatchMarkup = renderPage('active', previewData, '?search=Missing')
  const archivedMarkup = renderPage('archived', {
    page: 'admin-teachers',
    archivedTeachers: previewData.teachers,
  })

  assert.match(searchMarkup, /<form role="search"/)
  assert.match(searchMarkup, /<label[^>]*for="admin-teacher-search">Search teachers<\/label>/)
  assert.match(searchMarkup, /name="search"[^>]*value="ANA"/)
  assert.match(searchMarkup, /Ana Santos/)
  assert.doesNotMatch(searchMarkup, /Luis Rivera/)
  assert.match(noMatchMarkup, /No matching teachers/)
  assert.equal([...noMatchMarkup.matchAll(/>Clear search<\/button>/g)].length, 1)
  assert.doesNotMatch(archivedMarkup, /<form role="search"/)
  assert.match(pageSource, /window\.history\.pushState/)
  assert.match(pageSource, /window\.addEventListener\('popstate'/)
  assert.match(pageSource, /new URLSearchParams\(window\.location\.search\)/)
  assert.match(
    styleSource,
    /\.role-shell \.admin-teachers-page :is\([\s\S]*?\):focus-visible\s*\{[^}]*outline:\s*3px solid var\(--color-focus\);[^}]*box-shadow:\s*none;/,
  )
})

test('Admin teacher detail shows allowlisted fields and a working return link', () => {
  const detailMarkup = renderPage('detail', {
    page: 'admin-teachers',
    teacherDetail: {
      id: 7,
      first_name: 'Ana',
      middle_name: 'Maria',
      surname: 'Santos',
      username: 'ana.santos',
      position: 'Lead Teacher',
      status: 'Active',
      age: 36,
      birth_date: '1990-05-12',
      gender: 'Female',
      mobile_number: '09123456789',
      email: 'ana@example.test',
      barangay: 'San Antonio',
      street_address: '12 Sample Street',
      plain_password: 'fixture-only-secret',
    },
  })

  for (const value of [
    'Ana Maria Santos',
    'Lead Teacher',
    'Active',
    'ana.santos',
    '36',
    'May 12, 1990',
    'Female',
    '09123456789',
    'ana@example.test',
    'San Antonio',
    '12 Sample Street',
  ]) {
    assert.ok(detailMarkup.includes(value), `expected detail to include ${value}`)
  }
  assert.match(detailMarkup, /href="\/admin_teachers"[^>]*>Back to teachers<\/a>/)
  assert.doesNotMatch(detailMarkup, /fixture-only-secret|plain_password/)
  assert.doesNotMatch(detailMarkup, /<form|<button|Edit|Delete|Archive|Restore/)
})

test('Admin teacher detail shows a not-found state for an unmatched fixture ID', () => {
  const previousWindow = globalThis.window
  globalThis.window = {
    location: { href: 'https://icare.test/view_teacher/999', search: '' },
  }

  try {
    const markup = renderToStaticMarkup(
      createElement(AdminTeachers, {
        previewData: {
          page: 'admin-teachers',
          teacherDetail: null,
        },
        route: { view: 'detail', teacherId: 999 },
      }),
    )
    assert.match(markup, /Teacher not included in this preview/)
    assert.match(markup, /href="\/admin_teachers"[^>]*>Back to teachers<\/a>/)
    assert.doesNotMatch(markup, /Ana Maria Santos|fixture-only-secret/)
  } finally {
    if (previousWindow === undefined) delete globalThis.window
    else globalThis.window = previousWindow
  }
})

test('Admin app reads only the Admin teacher preview data block for these routes', () => {
  assert.match(
    appSource,
    /route\.page === 'adminTeachers'\)\s*\{\s*return readPreviewData\('admin-teachers'\)/,
  )
})
