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
const [{ default: SuperAdminTeachers }, { default: SuperAdminStudents }] =
  await Promise.all([
    viteServer.ssrLoadModule('/src/pages/superadmin/records/SuperAdminTeachers.jsx'),
    viteServer.ssrLoadModule('/src/pages/superadmin/records/SuperAdminStudents.jsx'),
  ])

test.after(async () => viteServer.close())

function renderPage(Component, props, search = '') {
  const previousWindow = globalThis.window
  const pathname = props.previewData?.page === 'superadmin-teachers'
    ? '/super_admin/teachers'
    : '/super_admin/students'
  globalThis.window = {
    location: {
      search,
      pathname,
      href: `http://localhost${pathname}${search}`,
    },
    history: { replaceState() {}, pushState() {} },
    addEventListener() {},
    removeEventListener() {},
  }

  try {
    return renderToStaticMarkup(createElement(Component, props))
  } finally {
    if (previousWindow === undefined) delete globalThis.window
    else globalThis.window = previousWindow
  }
}

function assertNativeLink(markup, href) {
  const link = markup
    .match(/<a\b[^>]*>/g)
    ?.find((tag) => tag.includes(`href="${href}"`))

  assert.ok(link, `Expected a link to ${href}`)
  assert.doesNotMatch(link, /\brole="button"/)
  return link
}

test('Teachers uses shadcn controls and keeps the preview table accessible', () => {
  const markup = renderPage(SuperAdminTeachers, {
    previewData: {
      page: 'superadmin-teachers',
      teachers: [{
        id: 11,
        first_name: 'Ava',
        surname: 'Tan',
        username: 'ava.tan',
        email: 'ava@example.test',
        mobile_number: '09170000000',
        status: 'Active',
        created_at: '2024-01-15',
      }],
    },
    route: { view: 'active', teacherId: null },
  })

  assert.match(markup, /data-slot="input"/)
  assert.match(markup, /data-slot="table"/)
  assert.match(markup, /data-slot="table-head"/)
  assert.match(markup, /data-slot="table-container"[^>]*role="region"/)
  assertNativeLink(markup, '/superadmin/view_teacher/11')
  assert.match(markup, /class="[^"]*superadmin-records-toolbar/)
  assert.match(markup, />All teachers<\/h2>/)
  assert.match(markup, /class="[^"]*superadmin-records-results/)
  assert.match(markup, /class="[^"]*superadmin-records-footer/)
  assert.match(markup, /1 teacher/)
  assert.match(markup, /aria-label="Teacher pages"/)
  assert.match(markup, /data-slot="pagination"/)
  assert.doesNotMatch(markup, /class="[^"]*\bbtn\b/)
  assert.match(
    markup,
    /<label for="teacher-search">Search<\/label>/,
  )
  assert.match(
    markup,
    /class="[^"]*superadmin-teachers-details-link[^"]*"/,
  )
})

test('Students uses shadcn controls and keeps filter and detail behavior', () => {
  const markup = renderPage(SuperAdminStudents, {
    previewData: {
      page: 'superadmin-students',
      students: [{
        id: 12,
        first_name: 'Mika',
        last_name: 'Reyes',
        section: 'Sunflower',
        status: 'Active',
        enrolled_at: '2024-02-10',
      }],
    },
    route: { view: 'active', studentId: null },
  })

  assert.match(markup, /data-slot="input"/)
  assert.match(markup, /data-slot="native-select"/)
  assert.match(markup, /data-slot="table"/)
  assert.match(markup, /data-slot="table-row"/)
  assertNativeLink(markup, '/superadmin/students/12')
  assert.match(markup, /<option[^>]*value="2024"/)
  assert.match(markup, /class="[^"]*superadmin-records-toolbar/)
  assert.match(markup, /superadmin-records-toolbar__field--search/)
  assert.match(markup, />All students<\/h2>/)
  assert.match(markup, /class="[^"]*superadmin-records-results/)
  assert.match(markup, /class="[^"]*superadmin-records-footer/)
  assert.match(markup, /1 student/)
  assert.match(markup, /aria-label="Student pages"/)
  assert.match(markup, /data-slot="pagination"/)
  assert.doesNotMatch(markup, /class="[^"]*\bbtn\b/)
  assert.match(
    markup,
    /<label for="student-search">Search<\/label>/,
  )
  assert.match(
    markup,
    /<label for="student-year">Year<\/label>/,
  )
  assert.match(
    markup,
    /class="[^"]*superadmin-students-details-link[^"]*"/,
  )
  assert.match(markup, /class="[^"]*h-7[^"]*min-h-11/)
  assert.match(markup, /<th[^>]*class="[^"]*text-right[^"]*"[^>]*>Details/)
  assert.match(markup, /<td[^>]*class="[^"]*text-right/)
  assertNativeLink(markup, '/superadmin/students/12')
})

test('Teacher information uses a scannable profile summary and preserves read-only details', () => {
  const markup = renderPage(SuperAdminTeachers, {
    previewData: {
      page: 'superadmin-teachers',
      teachers: [{
        id: 7,
        first_name: 'Ana',
        middle_name: 'Maria',
        surname: 'Santos',
        status: 'Active',
        created_at: '2026-01-15',
        birth_date: '1990-05-12',
        age: 36,
        gender: 'Female',
        username: 'ana.santos',
        email: 'ana@example.test',
        mobile_number: '09123456789',
        barangay: 'San Antonio',
        street_address: '12 Sample Street',
      }],
    },
    route: { view: 'detail', teacherId: 7 },
  })

  assert.match(markup, /data-slot="card"/)
  assert.match(markup, /data-slot="avatar"/)
  assert.match(markup, /data-slot="badge"/)
  assert.match(markup, /aria-labelledby="teacher-profile-name"/)
  assert.match(markup, /<h2 id="teacher-profile-name">Ana Maria Santos<\/h2>/)
  assert.match(markup, /Teacher ID/)
  assert.match(markup, />7<\/dd>/)
  assert.match(markup, />Active<\/span>/)
  assert.match(markup, /2026-01-15/)
  assert.equal([...markup.matchAll(/data-slot="card"/g)].length, 4)
  assert.match(markup, />Personal details<\/h3>/)
  assert.match(markup, />Contact details<\/h3>/)
  assert.match(markup, />Address<\/h3>/)
  assert.match(markup, /1990-05-12/)
  assert.match(markup, /ana@example\.test/)
  assert.match(markup, /12 Sample Street/)
  assert.match(markup, /href="\/super_admin\/teachers"[^>]*>Back to teachers<\/a>/)
})

test('Student information uses an initials summary and preserves student and family fields', () => {
  const markup = renderPage(SuperAdminStudents, {
    previewData: {
      page: 'superadmin-students',
      students: [{
        id: 12,
        first_name: 'Mika',
        last_name: 'Reyes',
        gender: 'Female',
        age: 4,
        section: 'Sunflower',
        status: 'Active',
        enrolled_at: '2024-02-10',
        enrollment: {
          date_applied: '2024-01-30',
          status: 'Approved',
          barangay: 'San Antonio',
          mother_first_name: 'Lina',
          mother_last_name: 'Reyes',
          mother_contact: '09170000001',
          mother_occupation: 'Teacher',
          mother_street: '12 Sample Street',
          mother_barangay: 'San Antonio',
          father_first_name: 'Marco',
          father_last_name: 'Reyes',
          father_contact: '09170000002',
          father_occupation: 'Driver',
          father_street: '12 Sample Street',
          father_barangay: 'San Antonio',
          guardian_first_name: 'Luz',
          guardian_last_name: 'Reyes',
          guardian_contact: '09170000003',
          guardian_occupation: 'Vendor',
        },
      }],
    },
    route: { view: 'detail', studentId: 12 },
  })

  assert.match(markup, /data-slot="card"/)
  assert.match(markup, /data-slot="avatar"/)
  assert.match(markup, /data-slot="avatar-fallback"[^>]*>MR<\/span>/)
  assert.match(markup, /data-slot="badge"/)
  assert.match(markup, /aria-labelledby="student-profile-name"/)
  assert.match(markup, /<h2 id="student-profile-name">Mika Reyes<\/h2>/)
  assert.match(markup, /Student ID/)
  assert.match(markup, /2024-02-10/)
  assert.match(markup, />Basic information<\/h3>/)
  assert.match(markup, />Enrollment details<\/h3>/)
  assert.match(markup, />Family details<\/h3>/)
  assert.match(markup, />Mother<\/h4>/)
  assert.match(markup, />Father<\/h4>/)
  assert.match(markup, />Guardian<\/h4>/)
  assert.match(markup, /12 Sample Street/)
  assert.doesNotMatch(markup, /<img/)
  assert.match(markup, /href="\/super_admin\/students"[^>]*>Back to students<\/a>/)
})

test('Teachers search updates without submit controls and has a clear icon action', () => {
  const markup = renderPage(SuperAdminTeachers, {
    previewData: {
      page: 'superadmin-teachers',
      teachers: [{
        id: 11,
        first_name: 'Ava',
        surname: 'Tan',
        username: 'ava.tan',
        email: 'ava@example.test',
        mobile_number: '09170000000',
        status: 'Active',
        created_at: '2024-01-15',
      }],
    },
    route: { view: 'active', teacherId: null },
  }, '?search=Ava')

  assert.match(markup, /value="Ava"/)
  assert.match(markup, /class="[^"]*superadmin-record-search-clear/)
  assert.match(markup, /aria-label="Clear search"/)
  assert.doesNotMatch(markup, />Search<\/button>|>Clear search<\/button>|type="submit"/)
})

test('Students filters update without submit controls and search can be cleared inline', () => {
  const markup = renderPage(SuperAdminStudents, {
    previewData: {
      page: 'superadmin-students',
      students: [{
        id: 12,
        first_name: 'Mika',
        last_name: 'Reyes',
        section: 'Sunflower',
        status: 'Active',
        enrolled_at: '2024-02-10',
      }],
    },
    route: { view: 'active', studentId: null },
  }, '?search=Mika&year=2024')

  assert.match(markup, /value="Mika"/)
  assert.match(markup, /aria-label="Clear search"/)
  assert.doesNotMatch(
    markup,
    />Apply filters<\/button>|>Clear filters<\/button>|type="submit"/,
  )
})

test('Teachers restores a requested page and keeps page links on the teacher route', () => {
  const teachers = Array.from({ length: 205 }, (_, index) => ({
    id: index + 1,
    first_name: 'Teacher',
    surname: String(index + 1),
    username: `teacher.${index + 1}`,
    email: `teacher${index + 1}@example.test`,
    mobile_number: '09170000000',
    status: 'Active',
    created_at: '2024-01-15',
  }))
  const markup = renderPage(SuperAdminTeachers, {
    previewData: { page: 'superadmin-teachers', teachers },
    route: { view: 'active', teacherId: null },
  }, '?page=2')

  assert.match(markup, />Page 2</)
  assert.match(markup, />Teacher 101<\/td>/)
  assert.match(markup, />Teacher 200<\/td>/)
  assert.doesNotMatch(markup, />Teacher 1<\/td>/)
  assert.match(markup, /href="\/super_admin\/teachers"/)
  assert.match(markup, /href="\/super_admin\/teachers\?page=3"/)
  assert.match(markup, /205 teachers/)
})

test('Students keep year filtering while restoring the requested page', () => {
  const students = Array.from({ length: 101 }, (_, index) => ({
    id: index + 1,
    first_name: 'Student',
    last_name: String(index + 1),
    section: 'Sunflower',
    status: 'Active',
    enrolled_at: '2024-02-10',
  }))
  const markup = renderPage(SuperAdminStudents, {
    previewData: { page: 'superadmin-students', students },
    route: { view: 'active', studentId: null },
  }, '?year=2024&page=2')

  assert.match(markup, />Page 2</)
  assert.match(markup, />Student 101<\/td>/)
  assert.doesNotMatch(markup, />Student 1<\/td>/)
  assert.match(markup, /href="\/super_admin\/students\?year=2024"/)
  assert.match(markup, /101 students/)
})

test('empty teacher results keep the count and disabled pager visible', () => {
  const markup = renderPage(SuperAdminTeachers, {
    previewData: { page: 'superadmin-teachers', teachers: [] },
    route: { view: 'active', teacherId: null },
  })

  assert.match(markup, />No teachers in this preview</)
  assert.match(markup, /0 teachers/)
  assert.match(markup, /aria-label="Teacher pages"/)
  assert.equal((markup.match(/data-disabled="true"/g) ?? []).length, 2)
})
