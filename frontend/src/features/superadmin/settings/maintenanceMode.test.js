import assert from 'node:assert/strict'
import test from 'node:test'
import {
  formatMaintenanceWindow,
  formatManila,
  fromManilaInput,
  isMaintenanceState,
  maintenanceFields,
  maintenanceSaveError,
  needsReload,
  toManilaInput,
  validateWindow,
} from './maintenanceMode.js'

const now = Date.parse('2026-12-10T00:00:00Z')
const valid = {
  state: 'scheduled',
  window: { starts_at: '2026-12-10T12:00:00+00:00', ends_at: '2026-12-10T14:00:00+00:00' },
  timezone: 'Asia/Manila',
  revision: 3,
}

test('accepts only the approved response shape', () => {
  assert.ok(isMaintenanceState(valid))
  assert.ok(isMaintenanceState({ ...valid, state: 'off', window: null, changed: true }))
  for (const data of [
    null,
    {},
    { ...valid, state: 'paused' },
    { ...valid, state: 'off' },
    { ...valid, window: null },
    { ...valid, window: { starts_at: 'soon', ends_at: valid.window.ends_at } },
    { ...valid, timezone: 'UTC' },
    { ...valid, revision: '3' },
  ]) {
    assert.equal(isMaintenanceState(data), false, JSON.stringify(data))
  }
})

test('converts between Manila form values and instants', () => {
  assert.equal(toManilaInput('2026-12-10T12:00:00+00:00'), '2026-12-10T20:00')
  assert.equal(fromManilaInput('2026-12-10T20:00'), '2026-12-10T20:00:00+08:00')
  for (const value of ['', '2026-12-10', 'soon', '2026-13-40T99:99']) {
    assert.equal(fromManilaInput(value), null, value)
  }
  assert.match(formatManila('2026-12-10T12:00:00+00:00'), /December 10, 2026.*8:00\sPM/)
})

test('applies the server ordering and 72 hour rules', () => {
  const at = (startsAt, endsAt, startNow = false) => validateWindow(
    { startNow, startsAt, endsAt }, now,
  )

  assert.deepEqual(at('2026-12-10T20:00', '2026-12-13T20:00'), {})
  assert.match(at('2026-12-10T20:00', '2026-12-13T20:01').endsAt, /72 hours/)
  assert.match(at('2026-12-10T20:00', '2026-12-10T20:00').endsAt, /after the start/)
  assert.match(at('2026-12-10T08:00', '2026-12-10T20:00').startsAt, /future/)
  assert.ok(at('', '2026-12-10T20:00').startsAt)
  assert.ok(at('2026-12-10T20:00', '').endsAt)
  assert.deepEqual(at('', '2026-12-13T08:00', true), {})
  assert.match(at('', '2026-12-13T08:01', true).endsAt, /72 hours/)
  assert.match(at('', '2026-12-10T08:00', true).endsAt, /future/)
})

test('builds exactly the fields each request allows', () => {
  const shared = { revision: 3, mutationId: 'id', password: 'pw', csrf: 'token' }
  const common = { expected_revision: '3', mutation_id: 'id', password: 'pw', csrf_token: 'token' }
  const values = { startsAt: '2026-12-10T20:00', endsAt: '2026-12-10T22:00' }

  assert.deepEqual(maintenanceFields({ ...shared, ...values, action: 'schedule' }), {
    start_now: 'false',
    starts_at: '2026-12-10T20:00:00+08:00',
    ends_at: '2026-12-10T22:00:00+08:00',
    ...common,
  })
  assert.deepEqual(maintenanceFields({ ...shared, ...values, action: 'start_now' }), {
    start_now: 'true', ends_at: '2026-12-10T22:00:00+08:00', ...common,
  })
  assert.deepEqual(maintenanceFields({ ...shared, action: 'cancel' }), common)
})

test('reloads after a conflict or an unconfirmed result only', () => {
  for (const status of [400, 403, 429]) assert.equal(needsReload({ status }), false)
  for (const status of [409, 503, undefined]) assert.equal(needsReload({ status }), true)
  assert.match(maintenanceSaveError({ status: 403 }), /Password/)
  assert.match(maintenanceSaveError({ status: 409, message: 'End it first.' }), /End it first/)
  assert.match(maintenanceSaveError({ status: 503 }), /could not be confirmed/)
})

test('describes audit values for the Activity Log', () => {
  assert.equal(formatMaintenanceWindow({ starts_at: null, ends_at: null }), 'No window')
  assert.match(formatMaintenanceWindow(valid.window), /8:00\sPM to .*10:00\sPM \(Asia\/Manila\)/)
  assert.equal(formatMaintenanceWindow(null), null)
})
