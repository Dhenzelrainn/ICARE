import assert from 'node:assert/strict'
import test from 'node:test'
import {
  buildSuperAdminTeacherDetailUrl,
  buildSuperAdminTeachersUrl,
  filterTeachers,
  getTeacherName,
  isSuperAdminTeacherDetailPayload,
  isSuperAdminTeacherListPayload,
  loadSuperAdminTeacherRecord,
  loadSuperAdminTeacherRecords,
} from './superadminTeachers.js'

const LIVE_TEACHER_ID = '123e4567-e89b-12d3-a456-426614174000'
const LIVE_TEACHER = {
  id: LIVE_TEACHER_ID,
  username: 'teacher.one',
  role: 'Teacher',
  status: 'active',
  created_at: '2026-11-20T10:00:00+00:00',
}

const teachers = [
  {
    id: 7,
    first_name: 'Ana',
    middle_name: 'Maria',
    surname: 'Santos',
    username: 'ana.santos',
    email: 'ana@example.test',
    mobile_number: '09123456789',
    status: 'Active',
  },
  {
    id: 12,
    first_name: 'Luis',
    middle_name: null,
    surname: 'Rivera',
    username: 'lrivera',
    email: 'luis@example.test',
    mobile_number: '09987654321',
    status: 'Archived',
  },
]

test('teacher search matches displayed record fields without case sensitivity', () => {
  assert.deepEqual(filterTeachers(teachers, 'ANA SANTOS'), [teachers[0]])
  assert.deepEqual(filterTeachers(teachers, '09987654321'), [teachers[1]])
  assert.deepEqual(filterTeachers(teachers, 'active'), [teachers[0]])
})

test('teacher search returns no rows when the local fixture has no match', () => {
  assert.deepEqual(filterTeachers(teachers, 'missing teacher'), [])
})

test('teacher name formatting omits missing middle names and extra spaces', () => {
  assert.equal(getTeacherName(teachers[0]), 'Ana Maria Santos')
  assert.equal(getTeacherName(teachers[1]), 'Luis Rivera')
})

test('live Teacher list URLs encode trimmed search and retain status scope and page', () => {
  assert.equal(
    buildSuperAdminTeachersUrl({
      view: 'active',
      search: '  Ana & Bob  ',
      page: 2,
    }),
    '/api/superadmin/teachers?view=active&search=Ana+%26+Bob&page=2',
  )
  assert.equal(
    buildSuperAdminTeachersUrl({ view: 'archived' }),
    '/api/superadmin/teachers?view=archived',
  )
  assert.equal(
    buildSuperAdminTeachersUrl({ view: 'active', page: 1 }),
    '/api/superadmin/teachers?view=active',
  )
})

test('live Teacher detail URLs accept only UUIDs', () => {
  assert.equal(
    buildSuperAdminTeacherDetailUrl(LIVE_TEACHER_ID),
    `/api/superadmin/teachers/${LIVE_TEACHER_ID}`,
  )
  assert.throws(
    () => buildSuperAdminTeacherDetailUrl('7'),
    /Teacher ID must be a UUID/,
  )
})

test('live Teacher list contract accepts active and inactive records with exact fields', () => {
  const payload = {
    data: [
      LIVE_TEACHER,
      { ...LIVE_TEACHER, status: 'inactive' },
    ],
    pagination: {
      page: 2,
      pageSize: 100,
      hasPrevious: true,
      hasNext: false,
    },
    search: 'teacher',
    view: 'active',
  }

  assert.equal(
    isSuperAdminTeacherListPayload(payload, {
      view: 'active',
      search: 'teacher',
      page: 2,
    }),
    true,
  )
})

test('live Teacher list contract accepts archived records only in archived view', () => {
  const payload = {
    data: [{ ...LIVE_TEACHER, status: 'archived' }],
    pagination: {
      page: 1,
      pageSize: 100,
      hasPrevious: false,
      hasNext: false,
    },
    search: '',
    view: 'archived',
  }

  assert.equal(
    isSuperAdminTeacherListPayload(payload, {
      view: 'archived',
      search: '',
      page: 1,
    }),
    true,
  )
})

test('live Teacher contracts reject extra fields, wrong roles, invalid statuses, and malformed pagination', () => {
  const payload = {
    data: [LIVE_TEACHER],
    pagination: {
      page: 1,
      pageSize: 100,
      hasPrevious: false,
      hasNext: false,
    },
    search: '',
    view: 'active',
  }
  const expected = { view: 'active', search: '', page: 1 }
  const invalidPayloads = [
    { ...payload, data: [{ ...LIVE_TEACHER, email: 'private@example.test' }] },
    { ...payload, data: [{ ...LIVE_TEACHER, role: 'Admin' }] },
    { ...payload, data: [{ ...LIVE_TEACHER, status: 'archived' }] },
    { ...payload, data: [{ ...LIVE_TEACHER, id: '7' }] },
    { ...payload, data: [{ ...LIVE_TEACHER, created_at: 'not-a-date' }] },
    {
      ...payload,
      data: [{
        ...LIVE_TEACHER,
        created_at: '2026-02-31T10:00:00+00:00',
      }],
    },
    { ...payload, total: 1 },
    {
      ...payload,
      pagination: { ...payload.pagination, pageSize: 50 },
    },
    {
      ...payload,
      pagination: { ...payload.pagination, page: 1.5 },
    },
    {
      ...payload,
      pagination: { ...payload.pagination, hasPrevious: true },
    },
    {
      ...payload,
      pagination: { ...payload.pagination, hasNext: true },
    },
    {
      ...payload,
      pagination: { ...payload.pagination, next: 2 },
    },
    { ...payload, view: 'archived' },
    { ...payload, search: 'different' },
  ]

  for (const invalid of invalidPayloads) {
    assert.equal(isSuperAdminTeacherListPayload(invalid, expected), false)
  }
})

test('live Teacher list contract rejects over-page results and invalid row counts', () => {
  const payload = {
    data: Array.from({ length: 101 }, (_, index) => ({
      ...LIVE_TEACHER,
      id: `123e4567-e89b-12d3-a456-${String(index).padStart(12, '0')}`,
    })),
    pagination: {
      page: 1,
      pageSize: 100,
      hasPrevious: false,
      hasNext: true,
    },
    search: '',
    view: 'active',
  }

  assert.equal(
    isSuperAdminTeacherListPayload(payload, {
      view: 'active',
      search: '',
      page: 1,
    }),
    false,
  )
})

test('live Teacher detail contract accepts one matching Teacher row only', () => {
  assert.equal(
    isSuperAdminTeacherDetailPayload(
      { data: LIVE_TEACHER },
      LIVE_TEACHER_ID,
    ),
    true,
  )
  assert.equal(
    isSuperAdminTeacherDetailPayload(
      { data: { ...LIVE_TEACHER, id: '223e4567-e89b-12d3-a456-426614174000' } },
      LIVE_TEACHER_ID,
    ),
    false,
  )
  assert.equal(
    isSuperAdminTeacherDetailPayload(
      { data: { ...LIVE_TEACHER, status: 'archived' } },
      LIVE_TEACHER_ID,
    ),
    true,
  )
  assert.equal(
    isSuperAdminTeacherDetailPayload(
      { data: { ...LIVE_TEACHER, role: 'Admin' } },
      LIVE_TEACHER_ID,
    ),
    false,
  )
  assert.equal(
    isSuperAdminTeacherDetailPayload(
      { data: { ...LIVE_TEACHER, mobile: '09123456789' } },
      LIVE_TEACHER_ID,
    ),
    false,
  )
  assert.equal(
    isSuperAdminTeacherDetailPayload(
      { data: [LIVE_TEACHER, LIVE_TEACHER] },
      LIVE_TEACHER_ID,
    ),
    false,
  )
})

test('live Teacher API loaders build URLs and reject invalid server payloads', async () => {
  const urls = []
  const listPayload = {
    data: [LIVE_TEACHER],
    pagination: {
      page: 1,
      pageSize: 100,
      hasPrevious: false,
      hasNext: false,
    },
    search: 'teacher',
    view: 'active',
  }
  const result = await loadSuperAdminTeacherRecords(
    { view: 'active', search: ' teacher ', page: 1 },
    async (url) => {
      urls.push(url)
      return listPayload
    },
  )

  assert.equal(result, listPayload)
  assert.deepEqual(urls, [
    '/api/superadmin/teachers?view=active&search=teacher',
  ])

  const detail = await loadSuperAdminTeacherRecord(
    LIVE_TEACHER_ID,
    async (url) => {
      urls.push(url)
      return { data: LIVE_TEACHER }
    },
  )
  assert.deepEqual(detail, { data: LIVE_TEACHER })
  assert.equal(
    urls[1],
    `/api/superadmin/teachers/${LIVE_TEACHER_ID}`,
  )

  await assert.rejects(
    loadSuperAdminTeacherRecords(
      { view: 'active', search: 'teacher', page: 1 },
      async () => ({ ...listPayload, data: [{ ...LIVE_TEACHER, role: 'Admin' }] }),
    ),
    /Teacher records are unavailable/,
  )
})
