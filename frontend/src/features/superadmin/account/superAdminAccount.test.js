import assert from 'node:assert/strict'
import test from 'node:test'
import {
  accountImageUrl,
  deactivateAccount,
  fullNameOf,
  getSuperAdminAccount,
  initialsOf,
  passwordProblem,
  photoFileError,
  saveSuperAdminAccount,
  updatePassword,
} from './superAdminAccount.js'

const account = {
  username: 'root.owner',
  role: 'SuperAdmin',
  first_name: 'Ana',
  middle_name: 'Cruz',
  last_name: 'Reyes',
  contact_number: '0917 000 0000',
  contact_email: 'ana@example.test',
  has_photo: false,
  has_cover: false,
  version: 2,
}
const keep = { file: null, remove: false }

function recorder(data) {
  const calls = []
  return {
    calls,
    send: async (path, options) => {
      calls.push([path, options])
      return { data }
    },
  }
}

test('reads the account and rejects an unexpected response', async () => {
  assert.deepEqual(await getSuperAdminAccount(recorder(account).send), account)
  for (const data of [null, { ...account, version: '2' }, { ...account, first_name: null }]) {
    await assert.rejects(getSuperAdminAccount(recorder(data).send))
  }
})

test('saves the editable fields, version, and CSRF token only', async () => {
  const { calls, send } = recorder(account)
  await saveSuperAdminAccount(
    { values: account, version: 2, images: { photo: keep, cover: keep } },
    'token',
    send,
  )
  const [path, options] = calls[0]
  assert.equal(path, '/api/superadmin/account')
  assert.equal(options.method, 'PUT')
  assert.deepEqual(Object.fromEntries(options.body), {
    csrf_token: 'token',
    version: '2',
    first_name: 'Ana',
    middle_name: 'Cruz',
    last_name: 'Reyes',
    contact_number: '0917 000 0000',
    contact_email: 'ana@example.test',
    photo_action: 'keep',
    cover_action: 'keep',
  })
})

test('sends staged photo and cover changes separately', async () => {
  const { calls, send } = recorder(account)
  const file = new Blob(['x'], { type: 'image/png' })
  await saveSuperAdminAccount({
    values: account,
    version: 2,
    images: { photo: { file, remove: false }, cover: { file: null, remove: true } },
  }, 'token', send)
  const { body } = calls[0][1]
  assert.equal(body.get('photo_action'), 'replace')
  assert.equal(body.get('photo').size, 1)
  assert.equal(body.get('cover_action'), 'remove')
  assert.equal(body.has('cover'), false)
})

test('posts password changes and deactivation with the CSRF header', async () => {
  const { calls, send } = recorder({ signed_out: true })
  await updatePassword({ current_password: 'a' }, 'token', send)
  await deactivateAccount('secret', 'token', send)
  assert.deepEqual(calls.map(([path, { method }]) => [method, path]), [
    ['POST', '/api/superadmin/account/password'],
    ['POST', '/api/superadmin/account/deactivate'],
  ])
  assert.equal(calls[1][1].headers['X-CSRF-Token'], 'token')
  assert.equal(calls[1][1].body, '{"password":"secret"}')
  await assert.rejects(deactivateAccount('x', 'token', recorder({}).send))
})

test('explains a password that Flask would refuse', () => {
  const good = { current_password: 'old-password', new_password: 'new-password', confirm_password: 'new-password' }
  assert.equal(passwordProblem(good), '')
  assert.match(passwordProblem({ ...good, current_password: '' }), /all three/)
  assert.match(passwordProblem({ ...good, new_password: 'short', confirm_password: 'short' }), /8 to 72/)
  assert.match(passwordProblem({ ...good, confirm_password: 'other-password' }), /do not match/)
  assert.match(passwordProblem({ ...good, current_password: 'new-password' }), /different/)
})

test('explains a rejected file before it is uploaded', () => {
  assert.equal(photoFileError({ type: 'image/webp', size: 5 * 1024 * 1024 }), '')
  assert.match(photoFileError({ type: 'image/gif', size: 10 }), /JPEG, PNG, or WebP/)
  assert.match(photoFileError({ type: 'image/png', size: 5 * 1024 * 1024 + 1 }), /5 MB or smaller/)
  assert.match(photoFileError({ type: 'image/png', size: 0 }), /empty/)
})

test('builds the display name, initials, and image addresses', () => {
  assert.equal(fullNameOf(account), 'Ana Cruz Reyes')
  assert.equal(fullNameOf({ first_name: 'Ana', middle_name: '', last_name: '' }), 'Ana')
  assert.equal(initialsOf(account), 'AR')
  assert.equal(initialsOf({ first_name: '', last_name: '' }), '')
  assert.equal(accountImageUrl('cover', 4), '/api/superadmin/account/cover?v=4')
})
