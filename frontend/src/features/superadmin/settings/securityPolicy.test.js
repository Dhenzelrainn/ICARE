import assert from 'node:assert/strict'
import test from 'node:test'
import {
  formatSecurityPolicy,
  isSecurityPolicy,
  securityFields,
  securitySaveError,
  validateSecurityValues,
} from './securityPolicy.js'

const policy = {
  max_session_hours: 24,
  idle_timeout_minutes: 30,
  max_failed_attempts: 5,
  lockout_minutes: 15,
  revision: 0,
}

test('accepts both bounds and rejects everything outside them', () => {
  for (const { name, min, max } of securityFields) {
    const message = `Enter a whole number from ${min} to ${max}.`
    for (const value of [String(min), String(max)]) {
      assert.equal(validateSecurityValues({ ...policy, [name]: value })[name], undefined)
    }
    for (const value of ['', '5.5', 'true', String(min - 1), String(max + 1)]) {
      assert.equal(validateSecurityValues({ ...policy, [name]: value })[name], message)
    }
  }
})

test('refuses an incomplete policy response', () => {
  assert.equal(isSecurityPolicy(policy), true)
  const missing = { ...policy }
  delete missing.lockout_minutes
  assert.equal(isSecurityPolicy(missing), false)
  assert.equal(isSecurityPolicy(null), false)
})

test('formats audit values with units', () => {
  assert.equal(
    formatSecurityPolicy(policy),
    'Maximum session length: 24 hours; Idle timeout: 30 minutes; '
      + 'Attempts before lockout: 5; Lockout duration: 15 minutes',
  )
  assert.equal(formatSecurityPolicy(null), null)
})

test('tells a signed-out user to sign in instead of retrying', () => {
  assert.equal(
    securitySaveError({ status: 401 }),
    'Your session ended. Reload the page to sign in again.',
  )
  assert.match(securitySaveError({}), /could not be confirmed/)
  assert.equal(securitySaveError({ status: 429, message: 'Locked.' }), 'Locked.')
})
