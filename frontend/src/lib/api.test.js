import assert from 'node:assert/strict'
import test, { afterEach } from 'node:test'
import { requestJson } from './api.js'

const originalFetch = globalThis.fetch

afterEach(() => {
  globalThis.fetch = originalFetch
})

test('requestJson uses same-origin credentials and returns parsed JSON', async () => {
  let request
  globalThis.fetch = async (path, options) => {
    request = { path, options }
    return {
      ok: true,
      json: async () => ({ data: [] }),
    }
  }

  const body = await requestJson('/api/superadmin/admins')

  assert.deepEqual(body, { data: [] })
  assert.equal(request.path, '/api/superadmin/admins')
  assert.equal(request.options.credentials, 'same-origin')
  assert.equal(request.options.headers.Accept, 'application/json')
})

test('requestJson does not allow callers to send credentials cross-origin', async () => {
  let request
  globalThis.fetch = async (_path, options) => {
    request = options
    return {
      ok: true,
      json: async () => ({ data: [] }),
    }
  }

  await requestJson('/api/superadmin/admins', {
    credentials: 'include',
    headers: { 'X-Requested-With': 'fetch' },
  })

  assert.equal(request.credentials, 'same-origin')
  assert.equal(request.headers.Accept, 'application/json')
  assert.equal(request.headers['X-Requested-With'], 'fetch')
})

test('requestJson surfaces a safe JSON error message', async () => {
  globalThis.fetch = async () => ({
    ok: false,
    json: async () => ({ error: 'Admin accounts are unavailable.' }),
  })

  await assert.rejects(
    requestJson('/api/superadmin/admins'),
    { message: 'Admin accounts are unavailable.' },
  )
})

test('requestJson preserves the HTTP status for page state handling', async () => {
  globalThis.fetch = async () => ({
    ok: false,
    status: 404,
    json: async () => ({ error: 'Student record not found.' }),
  })

  await assert.rejects(
    requestJson('/api/admin/students/123e4567-e89b-12d3-a456-426614174000'),
    (error) => {
      assert.equal(error.message, 'Student record not found.')
      assert.equal(error.status, 404)
      return true
    },
  )
})

test('requestJson uses a generic error for non-JSON error responses', async () => {
  globalThis.fetch = async () => ({
    ok: false,
    json: async () => {
      throw new SyntaxError('private response body')
    },
  })

  await assert.rejects(
    requestJson('/api/superadmin/admins'),
    { message: 'The request could not be completed.' },
  )
})
