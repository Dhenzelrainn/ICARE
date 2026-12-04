import assert from 'node:assert/strict'
import test from 'node:test'
import {
  formatAnnouncementTimestamp,
  formatAttachmentSize,
  toManilaDateTimeLocal,
} from './announcementPresentation.js'

test('announcement timestamps display in Asia/Manila', () => {
  const display = formatAnnouncementTimestamp('2026-12-01T02:30:00Z')

  assert.match(display, /Dec 1, 2026/)
  assert.match(display, /10:30 AM/)
})

test('announcement edit fields preserve Manila wall time from UTC values', () => {
  assert.equal(
    toManilaDateTimeLocal('2026-12-01T02:30:00Z'),
    '2026-12-01T10:30',
  )
  assert.equal(toManilaDateTimeLocal(null), '')
})

test('attachment sizes use readable binary units', () => {
  assert.equal(formatAttachmentSize(524288), '512 KiB')
  assert.equal(formatAttachmentSize(1048576), '1 MiB')
})
