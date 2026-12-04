import assert from 'node:assert/strict'
import test from 'node:test'
import { filterStudents, getStudentName, getStudentYear } from './superadminStudents.js'

const students = [
  {
    id: 24,
    first_name: 'Ava',
    last_name: 'Reyes',
    section: 'Sunflower',
    status: 'Active',
    enrolled_at: '2026-01-15',
  },
  {
    id: 25,
    first_name: 'Milo',
    last_name: 'Cruz',
    section: 'Moon',
    status: 'Graduated',
    enrolled_at: '2024-09-05',
  },
]

test('student search trims input and matches names, sections, and IDs locally', () => {
  assert.deepEqual(filterStudents(students, ' ava '), [students[0]])
  assert.deepEqual(filterStudents(students, 'sunflower'), [students[0]])
  assert.deepEqual(filterStudents(students, '25'), [students[1]])
})

test('student search returns all rows for a blank query and none for no matches', () => {
  assert.deepEqual(filterStudents(students, '  '), students)
  assert.deepEqual(filterStudents(students, 'no match'), [])
})

test('student year filtering uses the enrollment year and preserves other filters', () => {
  assert.deepEqual(filterStudents(students, '', '2024'), [students[1]])
  assert.deepEqual(filterStudents(students, 'ava', '2024'), [])
  assert.equal(getStudentYear(students[0]), '2026')
  assert.equal(getStudentYear({ enrolled_at: null }), '')
})

test('student names omit missing parts without introducing placeholder values', () => {
  assert.equal(getStudentName(students[0]), 'Ava Reyes')
  assert.equal(getStudentName({ first_name: 'Ava' }), 'Ava')
  assert.equal(getStudentName({}), '')
})
