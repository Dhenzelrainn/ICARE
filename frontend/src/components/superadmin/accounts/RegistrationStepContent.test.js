import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import test from 'node:test'
import path from 'node:path'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { fileURLToPath } from 'node:url'
import { createServer } from 'vite'

const frontendRoot = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  '../../../..',
)
const registrationStyles = await readFile(
  new URL('../../../../../static/css/superadmin-register-admin.css', import.meta.url),
  'utf8',
)
const viteServer = await createServer({
  root: frontendRoot,
  configFile: path.join(frontendRoot, 'vite.config.js'),
  logLevel: 'silent',
  server: { middlewareMode: true },
})
const { RegistrationStepContent } = await viteServer.ssrLoadModule(
  '/src/components/superadmin/accounts/RegistrationStepContent.jsx',
)
const { default: AdminRegistration } = await viteServer.ssrLoadModule(
  '/src/pages/superadmin/accounts/AdminRegistration.jsx',
)

test.after(async () => viteServer.close())

test('registration fields use shadcn field, input, and select controls', () => {
  const markup = renderToStaticMarkup(createElement(RegistrationStepContent, {
    currentStep: 1,
    values: {
      first_name: '',
      middle_name: '',
      surname: '',
      email: '',
      mobile: '',
      birth_date: '',
      age: '',
      gender: '',
    },
    errors: {
      first_name: 'First name is required.',
      gender: 'Select an option.',
    },
    barangays: [],
    barangayStatus: 'No barangays are available.',
    selectedPhoto: { name: 'admin-photo.png' },
    onChange() {},
    onPhotoChange() {},
  }))

  assert.match(markup, /data-slot="field"/)
  assert.match(markup, /data-slot="field-label"/)
  assert.match(markup, /data-slot="input"/)
  assert.match(markup, /data-slot="select-trigger"/)
  assert.match(markup, /data-slot="avatar"/)
  assert.match(markup, /data-slot="avatar-fallback"/)
  assert.match(markup, /data-slot="button"[^>]*registration-photo__button/)
  assert.match(markup, /Upload photo/)
  assert.match(markup, /registration-photo__input/)
  assert.match(markup, /type="file"/)
  assert.match(markup, /accept="image\/\*"/)
  assert.match(markup, /admin-photo\.png/)
  assert.match(markup, /The image stays in this preview and will not be uploaded\./)
  assert.match(markup, /for="first_name"/)
  assert.match(markup, /aria-describedby="first_name-error"/)
  assert.match(markup, /role="alert"[^>]*id="first_name-error"/)
  assert.match(markup, /id="gender"[^>]*aria-required="true"/)
  assert.equal(markup.match(/data-slot="input"/g)?.length, 12)
  assert.equal(markup.match(/data-slot="select-trigger"/g)?.length, 2)
})

test('registration actions use the shared shadcn button primitive', () => {
  const markup = renderToStaticMarkup(createElement(AdminRegistration))

  assert.match(markup, /data-slot="button"/)
  assert.match(markup, /Next: Address/)
  assert.match(markup, /href="\/super_admin\/admins"/)
  assert.match(markup, /Preview mode\. No account will be created\./)
})

test('embedded admin registration stays inside the Admins page', () => {
  const markup = renderToStaticMarkup(createElement(AdminRegistration, {
    embedded: true,
    onCancel() {},
  }))

  assert.match(markup, /<h2 id="registration-title">Register admin<\/h2>/)
  assert.match(markup, /type="button"[^>]*>Cancel<\/button>/)
  assert.doesNotMatch(markup, /<nav[^>]*Breadcrumb|href="\/super_admin\/admins"/)
  assert.match(markup, /Preview mode\. No account will be created\./)
})

test('registration shadcn controls keep ICARE sizing and focus visibility', () => {
  assert.match(
    registrationStyles,
    /registration-fields :is\(\[data-slot="input"\],\s*\[data-slot="select-trigger"\]\)[\s\S]*?min-height:\s*44px;/,
  )
  assert.match(
    registrationStyles,
    /registration-fields \[data-slot="input"\]:focus-visible[\s\S]*?outline:\s*1px solid var\(--color-muted\);/,
  )
  assert.match(
    registrationStyles,
    /registration-fields \[data-slot="select-trigger"\]:focus-visible[\s\S]*?outline:\s*3px solid var\(--color-focus\);/,
  )
  assert.match(
    registrationStyles,
    /registration-select-content \[data-slot="select-item"\][\s\S]*?min-height:\s*44px;/,
  )
})

test('registration summary aligns with the form below the desktop stepper', () => {
  assert.match(
    registrationStyles,
    /\.superadmin-portal \.registration-summary\s*\{\s*margin-top:\s*calc\(76px \+ var\(--space-6\)\);/,
  )
  assert.match(
    registrationStyles,
    /@media \(max-width: 1120px\)[\s\S]*?\.superadmin-portal \.registration-summary\s*\{[^}]*margin-top:\s*0;/,
  )
})

test('registration actions use the reference blue without changing shared tokens', () => {
  assert.match(
    registrationStyles,
    /--registration-action:\s*#0d6efd;/,
  )
  assert.match(
    registrationStyles,
    /registration-button--primary\s*\{[^}]*background(?:-color)?:\s*var\(--registration-action\);/,
  )
  assert.match(
    registrationStyles,
    /registration-button--primary:hover\s*\{[^}]*background(?:-color)?:\s*var\(--registration-action-hover\);/,
  )
})

test('photo upload control stays labeled, keyboard-visible, and touch-sized', () => {
  assert.match(
    registrationStyles,
    /registration-photo__button\s*\{[^}]*min-height:\s*44px;/,
  )
  assert.match(
    registrationStyles,
    /registration-photo__button:focus-visible\s*\{[^}]*outline:\s*3px solid var\(--color-focus\);/,
  )
  assert.match(
    registrationStyles,
    /registration-photo__input\s*\{[^}]*clip:\s*rect\(0,\s*0,\s*0,\s*0\);/,
  )
  assert.match(
    registrationStyles,
    /registration-photo \+ \.registration-field__hint\s*\{[^}]*margin-left:\s*calc\(4rem \+ var\(--space-3\)\);/,
  )
})
