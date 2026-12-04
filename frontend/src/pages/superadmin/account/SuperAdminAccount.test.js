import assert from 'node:assert/strict'
import path from 'node:path'
import test from 'node:test'
import { fileURLToPath } from 'node:url'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { createServer } from 'vite'

const frontendRoot = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  '../../../..',
)
const viteServer = await createServer({
  root: frontendRoot,
  configFile: path.join(frontendRoot, 'vite.config.js'),
  logLevel: 'silent',
  server: { middlewareMode: true },
})
const { default: SuperAdminAccount, AccountForm } = await viteServer.ssrLoadModule(
  '/src/pages/superadmin/account/SuperAdminAccount.jsx',
)
const { DeactivateCard, PasswordCard } = await viteServer.ssrLoadModule(
  '/src/pages/superadmin/account/AccountSecurity.jsx',
)

test.after(async () => viteServer.close())

const account = {
  username: 'root.owner',
  role: 'SuperAdmin',
  first_name: 'Ana',
  middle_name: '',
  last_name: 'Reyes',
  contact_number: '0917 000 0000',
  contact_email: '',
  has_photo: false,
  has_cover: false,
  version: 1,
}

const renderForm = (value) => renderToStaticMarkup(
  createElement(AccountForm, { account: value }),
)

function inputWith(markup, id) {
  return markup.match(new RegExp(`<input[^>]*id="${id}"[^>]*>`))?.[0] ?? ''
}

test('shows a loading status before the account arrives', () => {
  const markup = renderToStaticMarkup(createElement(SuperAdminAccount))
  assert.match(markup, /<h1>Account<\/h1>/)
  assert.match(markup, /role="status"[^>]*>Loading your account\./)
  assert.doesNotMatch(markup, /<form/)
})

test('heads the page with the name, contacts, and a Super Admin indicator', () => {
  const markup = renderForm(account)
  assert.match(markup, /<h2 id="account-name">Ana Reyes<\/h2>/)
  assert.match(markup, /class="account-role">[\s\S]*?Super Admin/)
  assert.match(markup, /0917 000 0000/)
  assert.match(markup, /No contact email yet/)
  const unnamed = renderForm({ ...account, first_name: '', last_name: '' })
  assert.match(unnamed, /<h2 id="account-name">root\.owner<\/h2>/)
  assert.match(unnamed, /lucide-user-round/)
})

test('labels every personal field and keeps the username read-only', () => {
  const markup = renderForm(account)
  for (const [id, label, value] of [
    ['account-first-name', 'First name', 'Ana'],
    ['account-middle-name', 'Middle name', ''],
    ['account-last-name', 'Last name', 'Reyes'],
    ['account-contact-number', 'Contact number', '0917 000 0000'],
    ['account-contact-email', 'Contact email', ''],
    ['account-username', 'Username', 'root.owner'],
  ]) {
    assert.match(markup, new RegExp(`for="${id}"[^>]*>${label}<`))
    assert.ok(inputWith(markup, id).includes(`value="${value}"`), id)
  }
  assert.match(inputWith(markup, 'account-username'), /readOnly/i)
  assert.match(markup, /does not change how you sign in/)
  assert.equal(markup.match(/type="submit"/g).length, 1)
})

test('uploads from the profile picture and edits the cover with icon buttons', () => {
  const empty = renderForm(account)
  assert.match(empty, /<button[^>]*class="account-hero__photo"[^>]*aria-label="Upload profile photo"/)
  assert.match(empty, /aria-label="Add cover photo"/)
  assert.doesNotMatch(empty, />(Upload photo|Add cover photo)</)
  assert.doesNotMatch(empty, /Remove photo|Remove cover/)

  const saved = renderForm({ ...account, has_photo: true, has_cover: true })
  assert.match(saved, /aria-label="Change profile photo"/)
  assert.match(saved, /aria-label="Edit cover photo"/)
  assert.match(saved, />Remove photo</)
  assert.match(saved, /aria-label="Remove cover photo"/)
})

test('asks for the current password before changing it', () => {
  const markup = renderToStaticMarkup(createElement(PasswordCard))
  for (const [id, autoComplete] of [
    ['account-current-password', 'current-password'],
    ['account-new-password', 'new-password'],
    ['account-confirm-password', 'new-password'],
  ]) {
    assert.match(inputWith(markup, id), /type="password"/)
    assert.match(inputWith(markup, id), new RegExp(`autoComplete="${autoComplete}"`, 'i'))
  }
  assert.match(markup, />Update password</)
})

test('offers deactivation, not deletion', () => {
  const markup = renderToStaticMarkup(createElement(DeactivateCard))
  assert.match(markup, />Deactivate account</)
  assert.match(markup, /Your records are kept\./)
  assert.doesNotMatch(markup, /[Dd]elete/)
})
