import assert from 'node:assert/strict'
import test from 'node:test'
import {
  buildAdminStudentsUrl,
  formatAdminStudentDate,
  getAdminStudentName,
  isAdminStudentPayload,
  isAdminStudentsPayload,
} from './adminStudents.js'

const student = {
  id: '00112233-4455-4677-8899-aabbccddeeff',
  first_name: 'Ava',
  last_name: 'Reyes',
  created_at: '2026-10-01T08:30:00+00:00',
}

test('Admin student URL trims and encodes search without adding a blank query', () => {
  assert.equal(
    buildAdminStudentsUrl('  Ava & Noah  '),
    '/api/admin/students?search=Ava+%26+Noah',
  )
  assert.equal(buildAdminStudentsUrl('  '), '/api/admin/students')
})

test('Admin student list payload accepts only the approved fields and query', () => {
  assert.equal(
    isAdminStudentsPayload({ data: [student], search: 'AVA' }, 'AVA'),
    true,
  )
  assert.equal(
    isAdminStudentsPayload({ data: [student], search: 'ava' }, 'AVA'),
    false,
  )
  assert.equal(
    isAdminStudentsPayload({
      data: [{ ...student, daycare_id: 'private-daycare-id' }],
      search: 'AVA',
    }, 'AVA'),
    false,
  )
  assert.equal(
    isAdminStudentsPayload({ data: [student], search: 'AVA', total: 1 }, 'AVA'),
    false,
  )
})

test('Admin student detail payload accepts one exact approved record', () => {
  assert.equal(isAdminStudentPayload({ data: student }), true)
  assert.equal(
    isAdminStudentPayload({ data: { ...student, section: 'Sunflower' } }),
    false,
  )
  assert.equal(
    isAdminStudentPayload({
      data: { ...student, id: 'not-a-uuid' },
    }),
    false,
  )
})

test('Admin student presentation trims names and formats record dates', () => {
  assert.equal(getAdminStudentName(student), 'Ava Reyes')
  assert.equal(
    formatAdminStudentDate(student.created_at),
    'Oct 1, 2026',
  )
  assert.equal(
    formatAdminStudentDate(student.created_at, true),
    'October 1, 2026',
  )
  assert.equal(formatAdminStudentDate('unknown'), 'unknown')
})
