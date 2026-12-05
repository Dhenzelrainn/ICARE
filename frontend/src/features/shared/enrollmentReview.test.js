import assert from 'node:assert/strict'
import test from 'node:test'
import { displayMobile, fullName, sameMobile } from './enrollmentReview.js'

test('a full name skips parts that were left blank', () => {
  assert.equal(fullName('Ana', '', ' Muñoz ', undefined), 'Ana Muñoz')
  assert.equal(fullName('Juan', 'B.', 'Dela Cruz', 'III'), 'Juan B. Dela Cruz III')
})

test('mobile numbers are grouped, and anything else is left as typed', () => {
  assert.equal(displayMobile('09171234567'), '0917 123 4567')
  assert.equal(displayMobile('+63 (917) 123-4567'), '+63 917 123 4567')
  assert.equal(displayMobile('0917123456789'), '0917123456789')
})

test('the same phone is recognised in either format', () => {
  assert.equal(sameMobile('0917 123 4567', '+63 (917) 123-4567'), true)
  assert.equal(sameMobile('09171234567', '09171234568'), false)
  assert.equal(sameMobile('', ''), false)
})
