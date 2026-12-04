import assert from 'node:assert/strict'
import test from 'node:test'
import { isAdminProfilePayload } from './adminProfile.js'

const validPayload = {
  data: {
    username: 'admin.one',
    role: 'Admin',
    status: 'Active',
  },
}

test('Admin profile payload accepts the approved identity fields', () => {
  assert.equal(isAdminProfilePayload(validPayload), true)
})

test('Admin profile payload rejects fields outside the approved contract', () => {
  assert.equal(
    isAdminProfilePayload({
      data: { ...validPayload.data, email: 'private@example.test' },
    }),
    false,
  )
  assert.equal(
    isAdminProfilePayload({ ...validPayload, extra: 'value' }),
    false,
  )
})

test('Admin profile payload rejects missing or unexpected identity values', () => {
  assert.equal(
    isAdminProfilePayload({
      data: { ...validPayload.data, username: '  ' },
    }),
    false,
  )
  assert.equal(
    isAdminProfilePayload({
      data: { ...validPayload.data, role: 'Teacher' },
    }),
    false,
  )
  assert.equal(
    isAdminProfilePayload({
      data: { ...validPayload.data, status: 'Inactive' },
    }),
    false,
  )
})
