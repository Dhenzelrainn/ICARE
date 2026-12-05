import assert from 'node:assert/strict'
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
const { SuperAdminTeacherLiveView } = await viteServer.ssrLoadModule(
  '/src/pages/superadmin/records/SuperAdminTeachers.jsx',
)

test.after(async () => viteServer.close())

const teacherId = '123e4567-e89b-12d3-a456-426614174000'
const activeTeacher = {
  id: teacherId,
  username: 'teacher.one',
  role: 'Teacher',
  status: 'active',
  created_at: '2026-11-20T10:00:00+00:00',
}
const pagination = {
  page: 1,
  pageSize: 100,
  hasPrevious: false,
  hasNext: false,
}

function renderLiveView(props) {
  return renderToStaticMarkup(
    createElement(SuperAdminTeacherLiveView, {
      searchInput: '',
      onSearchChange() {},
      onClear() {},
      getPageHref: (page) => `/super_admin/teachers?page=${page}`,
      onPageChange() {},
      ...props,
    }),
  )
}

test('live Teacher list shows only approved account fields and omits the total count', () => {
  const markup = renderLiveView({
    route: { view: 'active' },
    state: 'success',
    payload: {
      data: [activeTeacher],
      pagination,
      search: '',
      view: 'active',
    },
  })

  assert.match(markup, /<th[^>]*>ID<\/th>/)
  assert.match(markup, /<th[^>]*>Username<\/th>/)
  assert.match(markup, /<th[^>]*>Status<\/th>/)
  assert.match(markup, /<th[^>]*>Registered<\/th>/)
  assert.match(markup, /teacher\.one/)
  assert.match(markup, />active<\/span>/)
  assert.match(markup, /href="\/superadmin\/view_teacher\/123e4567-e89b-12d3-a456-426614174000"/)
  assert.doesNotMatch(
    markup,
    /first_name|surname|email|mobile|address|Personal details|Contact details/,
  )
  assert.doesNotMatch(markup, /class="admin-accounts-count"/)
  assert.doesNotMatch(markup, /superadmin-records-footer/)

  const paged = renderLiveView({
    route: { view: 'active' },
    state: 'success',
    payload: {
      data: [activeTeacher],
      pagination: { ...pagination, hasNext: true },
      search: '',
      view: 'active',
    },
  })
  assert.match(paged, /superadmin-records-footer--pagination-only/)
})

test('live archived Teacher list shows the server status and username search', () => {
  const archivedTeacher = { ...activeTeacher, status: 'archived' }
  const markup = renderLiveView({
    route: { view: 'archived' },
    state: 'success',
    payload: {
      data: [archivedTeacher],
      pagination,
      search: 'teacher',
      view: 'archived',
    },
    searchInput: 'teacher',
  })

  assert.match(markup, />All archived teachers<\/h2>/)
  assert.match(markup, /<label for="teacher-search">Search<\/label>/)
  assert.match(markup, /placeholder="Username or teacher ID"/)
  assert.match(markup, />archived<\/span>/)
  assert.doesNotMatch(markup, /class="admin-accounts-count"/)
})

test('live Teacher list identifies loading, empty, and unavailable states', () => {
  const loading = renderLiveView({
    route: { view: 'active' },
    state: 'loading',
  })
  const empty = renderLiveView({
    route: { view: 'active' },
    state: 'success',
    payload: {
      data: [],
      pagination,
      search: 'missing',
      view: 'active',
    },
    searchInput: 'missing',
  })
  const error = renderLiveView({
    route: { view: 'active' },
    state: 'error',
  })

  assert.match(loading, /role="status"[^>]*>Loading teacher records\./)
  assert.match(empty, /No matching teachers/)
  assert.match(error, /role="alert"[^>]*>Teacher records are unavailable\./)
  assert.doesNotMatch(empty, /class="admin-accounts-count"/)
})

test('live Teacher detail uses username initials and only the approved profile fields', () => {
  const markup = renderLiveView({
    route: { view: 'detail', teacherId },
    state: 'success',
    payload: { data: activeTeacher },
  })

  assert.match(markup, /data-slot="avatar-fallback"[^>]*>TO<\/span>/)
  assert.match(markup, /<h2 id="teacher-profile-name">teacher\.one<\/h2>/)
  assert.match(markup, /Teacher ID/)
  assert.match(markup, /Teacher/)
  assert.match(markup, /Status/)
  assert.match(markup, /Registered/)
  assert.match(
    markup,
    /<time dateTime="2026-11-20T10:00:00\+00:00">2026-11-20<\/time>/,
  )
  assert.doesNotMatch(
    markup,
    /Personal details|Contact details|Address|Email|Mobile number|Birthday|Not provided/,
  )
  assert.doesNotMatch(markup, /<form|<button|Edit|Delete|Archive|Restore/)
})

test('live Teacher detail distinguishes loading, unavailable, and not-found states', () => {
  const loading = renderLiveView({
    route: { view: 'detail', teacherId },
    state: 'loading',
  })
  const unavailable = renderLiveView({
    route: { view: 'detail', teacherId },
    state: 'error',
  })
  const notFound = renderLiveView({
    route: { view: 'detail', teacherId },
    state: 'error',
    errorStatus: 404,
  })

  assert.match(loading, /role="status"[^>]*>Loading teacher details\./)
  assert.match(
    unavailable,
    /role="alert"[^>]*>Teacher details are unavailable\./,
  )
  assert.match(notFound, /Teacher record not found/)
})
