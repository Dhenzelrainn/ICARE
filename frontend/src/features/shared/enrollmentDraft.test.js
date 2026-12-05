import assert from 'node:assert/strict'
import test from 'node:test'
import { clearDraft, keepDraft, readDraft, writeDraft } from './enrollmentDraft.js'

// Stored entries are own enumerable keys, as in a browser Storage object.
const storage = Object.create({
  getItem(key) { return Object.hasOwn(this, key) ? this[key] : null },
  setItem(key, value) { this[key] = String(value) },
  removeItem(key) { delete this[key] },
})
Object.defineProperty(globalThis, 'sessionStorage', { value: storage, configurable: true })

test('a draft is read back until it is cleared, and other keys are left alone', () => {
  storage.setItem('other', '1')
  writeDraft('step', 2)
  assert.equal(readDraft('step', 0), 2)

  clearDraft()
  assert.equal(readDraft('step', 0), 0)
  assert.equal(storage.getItem('other'), '1')
})

test('another school year drops the draft; a new Privacy Notice does not', () => {
  clearDraft()
  // An older stamp also held the notice version.
  assert.equal(keepDraft('2026-2027:1'), true)
  writeDraft('step', 2)
  assert.equal(keepDraft('2026-2027'), true)
  assert.equal(readDraft('step', 0), 2)
  assert.equal(keepDraft('2027-2028'), false)
  assert.equal(readDraft('step', 0), 0)
})
