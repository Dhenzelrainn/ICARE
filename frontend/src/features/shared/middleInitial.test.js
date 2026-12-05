import assert from 'node:assert/strict'
import test from 'node:test'
import { formatInitial } from './middleInitial.js'

test('a typed letter becomes a capital with a dot', () => {
  assert.equal(formatInitial('b'), 'B.')
  assert.equal(formatInitial('ñ'), 'Ñ.')
  assert.equal(formatInitial('bautista'), 'B.')
  assert.equal(formatInitial('B.a', 'B.'), 'B.')
})

test('deleting clears it, and non-letters are ignored', () => {
  assert.equal(formatInitial('B', 'B.'), '')
  assert.equal(formatInitial('', 'B.'), '')
  assert.equal(formatInitial('1.'), '')
})
