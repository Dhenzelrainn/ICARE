import assert from 'node:assert/strict'
import test from 'node:test'
import { batchLabel, suggestBatch } from './enrollmentDecision.js'

const batch = (name, session_period, slots_left, section = 'Pre-K') => (
  { id: name, section, name, session_period, slots_left }
)

test('the preferred session wins while it has a seat', () => {
  const batches = [batch('A', 'AM', 1), batch('B', 'PM', 9)]
  assert.equal(suggestBatch(batches, 'AM').name, 'A')
})

test('a full preference, or none, takes the batch with the most seats', () => {
  const batches = [batch('A', 'AM', 0), batch('B', 'PM', 2), batch('C', 'PM', 5)]
  assert.equal(suggestBatch(batches, 'AM').name, 'C')
  assert.equal(suggestBatch(batches, null).name, 'C')
})

test('ties go by name and no free seat gives nothing', () => {
  assert.equal(suggestBatch([batch('B', 'AM', 3), batch('A', 'PM', 3)], null).name, 'A')
  assert.equal(suggestBatch([batch('A', 'AM', 0)], 'AM'), null)
  assert.equal(suggestBatch([], null), null)
})

test('the label shows the session and the seats left', () => {
  assert.equal(batchLabel(batch('Morning', 'AM', 1)), 'Pre-K Morning (AM), 1 slot left')
  assert.equal(batchLabel(batch('Morning', 'AM', 0)), 'Pre-K Morning (AM), full')
})
