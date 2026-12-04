import assert from 'node:assert/strict'
import test from 'node:test'
import {
  ANNOUNCEMENT_STATUS_FILTERS,
  validateAttachmentSelection,
} from './announcementFormRules.js'

test('management filters include each supported lifecycle status', () => {
  assert.deepEqual(
    ANNOUNCEMENT_STATUS_FILTERS.map(([value]) => value),
    ['all', 'draft', 'scheduled', 'published', 'expired', 'archived'],
  )
})

test('attachment selection accepts five files within the approved limits', () => {
  const files = Array.from({ length: 5 }, () => ({ size: 10 * 1024 * 1024 }))

  assert.equal(validateAttachmentSelection(files), '')
})

test('attachment selection rejects more than five files', () => {
  const files = Array.from({ length: 6 }, () => ({ size: 1 }))

  assert.match(validateAttachmentSelection(files), /no more than 5 files/)
})

test('attachment selection rejects an oversized file', () => {
  assert.match(
    validateAttachmentSelection([{ size: 10 * 1024 * 1024 + 1 }]),
    /10 MiB or smaller/,
  )
})
