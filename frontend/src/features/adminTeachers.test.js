import assert from 'node:assert/strict'
import test from 'node:test'
import {
  buildAdminTeachersSearchUrl,
  filterAdminTeachers,
  getAdminTeacherName,
} from './adminTeachers.js'

const teachers = [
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
]

test('Admin teacher search trims input and matches displayed names without case sensitivity', () => {
  assert.deepEqual(filterAdminTeachers(teachers, '  aNA saNtos  '), [teachers[0]])
  assert.deepEqual(filterAdminTeachers(teachers, 'RIVERA'), [teachers[1]])
})

test('Admin teacher search ignores non-name fields and returns all rows for blank input', () => {
  assert.deepEqual(filterAdminTeachers(teachers, 'Lead Teacher'), [])
  assert.deepEqual(filterAdminTeachers(teachers, '12'), [])
  assert.deepEqual(filterAdminTeachers(teachers, '   '), teachers)
  assert.deepEqual(filterAdminTeachers(teachers, 'Missing'), [])
})

test('Admin teacher names omit missing parts and trim whitespace', () => {
  assert.equal(
    getAdminTeacherName({ first_name: ' Ana ', surname: ' Santos ' }),
    'Ana Santos',
  )
  assert.equal(getAdminTeacherName({ first_name: '', surname: null }), '')
})

test('Admin teacher search URL preserves other query state and the hash', () => {
  assert.equal(
    buildAdminTeachersSearchUrl(
      'https://icare.test/admin_teachers?filter=active&search=old#records',
      '  Ana & Luis  ',
    ),
    '/admin_teachers?filter=active&search=Ana+%26+Luis#records',
  )
  assert.equal(
    buildAdminTeachersSearchUrl(
      'https://icare.test/admin_teachers?filter=active&search=old#records',
      '',
    ),
    '/admin_teachers?filter=active#records',
  )
})
