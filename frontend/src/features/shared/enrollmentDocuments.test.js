import assert from 'node:assert/strict'
import test from 'node:test'
import {
  canAddFile, documentStatus, fileProblem, MAX_FILE_BYTES,
} from './enrollmentDocuments.js'

test('only PDF, JPG and PNG up to 5 MB are offered to the server', () => {
  assert.equal(fileProblem({ name: 'Birth.PDF', size: 10 }), '')
  assert.equal(fileProblem({ name: 'card.jpeg', size: MAX_FILE_BYTES }), '')
  assert.ok(fileProblem({ name: 'card.heic', size: 10 }))
  assert.ok(fileProblem({ name: 'card.png', size: MAX_FILE_BYTES + 1 }))
  assert.ok(fileProblem({ name: 'card.png', size: 0 }))
})

test('status text and when another file fits', () => {
  assert.equal(documentStatus({ state: 'missing', files: 0 }), 'To follow')
  assert.equal(documentStatus({ state: 'returned', files: 0, reason: 'Blurred' }), 'Returned: Blurred')
  assert.equal(canAddFile({ state: 'uploaded', files: 1 }), true)
  assert.equal(canAddFile({ state: 'uploaded', files: 2 }), false)
  assert.equal(canAddFile({ state: 'accepted', files: 1 }), false)
})
