import assert from 'node:assert/strict'
import test from 'node:test'
import { changeForm, toForm, toPayload } from './enrollmentSettings.js'

test('a new year starts closed, unconfirmed and needing the birth certificate', () => {
  const form = toForm(null)

  assert.equal(form.enabled, false)
  assert.equal(form.confirmed, false)
  assert.deepEqual(form.requirements, ['birth_certificate'])
  assert.deepEqual(toPayload(null, form).school_year_id, null)
  assert.equal(toPayload(null, form).revision, 0)
})

test('changing an eligibility rule clears the confirmation, other edits keep it', () => {
  const form = { ...toForm(null), confirmed: true }

  assert.equal(changeForm(form, 'age_cutoff_on', '2026-06-15').confirmed, false)
  assert.equal(changeForm(form, 'programs', []).confirmed, false)
  assert.equal(changeForm(form, 'requirements', []).confirmed, false)
  assert.equal(changeForm(form, 'closes_at', '2026-07-01T17:00').confirmed, true)
})

test('a saved year round-trips into the payload with numbers and unset values', () => {
  const year = {
    school_year_id: 'year-1',
    revision: 3,
    name: '2026-2027',
    programs: [{ name: 'Pre-K1', min_age_months: 36, max_age_months: 47 }],
    requirements: [{ code: 'health_record', is_required: true }],
    batches: [{ id: 'b1', section: 'Pre-K', name: 'Old', session_period: null, capacity: null }],
  }
  const payload = toPayload(year, toForm(year))

  assert.equal(payload.revision, 3)
  assert.deepEqual(payload.settings.programs, year.programs)
  assert.deepEqual(payload.settings.requirements, ['health_record'])
  assert.deepEqual(payload.settings.batches, year.batches)
})
