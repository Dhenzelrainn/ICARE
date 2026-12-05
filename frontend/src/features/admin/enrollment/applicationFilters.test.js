import assert from 'node:assert/strict'
import test from 'node:test'
import { choicesFor, filterApplications, noFilters, statusTone } from './applicationFilters.js'

const rows = [
  { child_name: 'Ana Muñoz', reference: 'ENR-AAA1', school_year: '2026-2027', status: 'Pending Review', program: 'Pre-K 1', enrollment_method: 'online' },
  { child_name: 'Ben Cruz', reference: 'ENR-BBB2', school_year: '2025-2026', status: 'Approved', program: 'Pre-K 2', enrollment_method: 'assisted_walk_in' },
]
const found = (change) => filterApplications(rows, { ...noFilters, ...change }).map((row) => row.reference)

test('search matches the child or the reference, ignoring case', () => {
  assert.deepEqual(found({}), ['ENR-AAA1', 'ENR-BBB2'])
  assert.deepEqual(found({ search: ' MUÑOZ ' }), ['ENR-AAA1'])
  assert.deepEqual(found({ search: 'bbb' }), ['ENR-BBB2'])
})

test('filters combine', () => {
  assert.deepEqual(found({ year: '2025-2026', status: 'Approved', program: 'Pre-K 2' }), ['ENR-BBB2'])
  assert.deepEqual(found({ year: '2025-2026', status: 'Pending Review' }), [])
})

test('choices are unique and sorted, and each status has a tone', () => {
  assert.deepEqual(choicesFor([...rows, rows[0]], 'school_year'), ['2025-2026', '2026-2027'])
  assert.equal(statusTone('Rejected'), 'error')
  assert.equal(statusTone('Something else'), 'neutral')
})

test('the method filter separates online from assisted walk-in', () => {
  assert.deepEqual(found({ method: 'online' }), ['ENR-AAA1'])
  assert.deepEqual(found({ method: 'assisted_walk_in' }), ['ENR-BBB2'])
})
