import assert from 'node:assert/strict'
import test from 'node:test'
import { paginateSuperAdminRecords } from './superadminRecords.js'

test('pagination keeps the Admin Accounts page size and returns the requested slice', () => {
  const records = Array.from({ length: 205 }, (_, index) => ({ id: index + 1 }))

  assert.deepEqual(paginateSuperAdminRecords(records, 2), {
    data: records.slice(100, 200),
    page: 2,
    pageSize: 100,
    total: 205,
    hasPrevious: true,
    hasNext: true,
  })
})

test('pagination clamps invalid and out-of-range pages to a valid page', () => {
  const records = Array.from({ length: 101 }, (_, index) => ({ id: index + 1 }))

  assert.deepEqual(paginateSuperAdminRecords(records, 0), {
    data: records.slice(0, 100),
    page: 1,
    pageSize: 100,
    total: 101,
    hasPrevious: false,
    hasNext: true,
  })
  assert.deepEqual(paginateSuperAdminRecords(records, 99), {
    data: records.slice(100),
    page: 2,
    pageSize: 100,
    total: 101,
    hasPrevious: true,
    hasNext: false,
  })
})

test('a caller can choose a smaller page size', () => {
  const records = Array.from({ length: 25 }, (_, index) => ({ id: index + 1 }))
  const last = paginateSuperAdminRecords(records, 3, 10)

  assert.deepEqual(last.data, records.slice(20))
  assert.equal(last.pageSize, 10)
  assert.equal(last.hasNext, false)
})

test('empty record lists still have one disabled-pager page', () => {
  assert.deepEqual(paginateSuperAdminRecords([], 1), {
    data: [],
    page: 1,
    pageSize: 100,
    total: 0,
    hasPrevious: false,
    hasNext: false,
  })
})
