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
const viteServer = await createServer({
  root: frontendRoot,
  configFile: path.join(frontendRoot, 'vite.config.js'),
  logLevel: 'silent',
  server: { middlewareMode: true },
})
const { default: SuperAdminAdminRecords } = await viteServer.ssrLoadModule(
  '/src/pages/superadmin/records/SuperAdminAdminRecords.jsx',
)
const appSource = await readFile(new URL('../../../App.jsx', import.meta.url), 'utf8')
const pageSource = await readFile(
  new URL('./SuperAdminAdminRecords.jsx', import.meta.url),
  'utf8',
)

test.after(async () => viteServer.close())

const admin = {
  id: 42,
  username: 'mia.santos',
  first_name: 'Mia',
  middle_name: null,
  surname: 'Santos',
  created_at: '2026-11-20T10:00:00+00:00',
  birth_date: '1990-05-12',
  age: 36,
  gender: 'Female',
  mobile: '09123456789',
  email: 'mia@example.test',
  barangay: 'San Antonio',
  street: '12 Sample Street',
}

function renderPage(view, previewData = null, adminId = 42) {
  return renderToStaticMarkup(createElement(SuperAdminAdminRecords, {
    previewData,
    route: { view, adminId },
  }))
}

test('Admin record routes use their preview payload and shared Admin navigation', () => {
  assert.match(
    appSource,
    /adminRecords: lazy\(\(\) => import\('\.\/pages\/superadmin\/records\/SuperAdminAdminRecords\.jsx'\)\)/,
  )
  assert.match(
    appSource,
    /readPreviewData\('superadmin-admins'\)/,
  )
  assert.match(appSource, /activePage={route\.navPage \?\? route\.page}/)
  assert.match(appSource, /adminRecords: 'Loading admin records\.'/)
  assert.doesNotMatch(pageSource, /requestJson|fetch\(/)
})

test('archived Admins show an unavailable state without preview data', () => {
  const markup = renderPage('archived')

  assert.match(markup, /Archived admin accounts/)
  assert.match(markup, /unavailable outside the local preview/)
  assert.equal(
    markup.match(/Archived admin records are unavailable outside the local preview\./g)?.length,
    1,
  )
  assert.doesNotMatch(markup, /mia\.santos|<table/)
})

test('archived Admins show a clear empty state for an empty preview list', () => {
  const markup = renderPage('archived', {
    page: 'superadmin-admins',
    admins: [],
    archivedAdmins: [],
  })

  assert.match(markup, /No archived admin accounts in this preview/)
  assert.match(markup, /Local preview data/)
  assert.doesNotMatch(markup, /unavailable outside the local preview/)
})

test('archived Admins show preview rows with detail navigation only', () => {
  const markup = renderPage('archived', {
    page: 'superadmin-admins',
    admins: [],
    archivedAdmins: [admin],
  })

  assert.match(markup, /mia\.santos/)
  assert.match(markup, /Mia Santos/)
  assert.match(markup, /2026-11-20/)
  const detailsLink = markup.match(
    /<a\b[^>]*href="\/superadmin\/view_admin\/42"[^>]*>/,
  )?.[0]
  assert.ok(detailsLink)
  assert.doesNotMatch(detailsLink, /\brole="button"/)
  assert.match(detailsLink, /class="[^"]*h-7/)
  assert.match(markup, /Local preview data/)
  assert.doesNotMatch(markup, /<button|<form|Restore|Delete/)
})

test('Admin details render fixture fields and return to Admin accounts', () => {
  const markup = renderPage('detail', {
    page: 'superadmin-admins',
    admins: [admin],
    archivedAdmins: [],
  })

  for (const value of [
    'Admin information',
    'First Name',
    'Mia',
    'Middle Name',
    'Not provided',
    'Birth Date',
    '1990-05-12',
    'Mobile Number',
    'mia@example.test',
    'San Antonio',
    '12 Sample Street',
    'Read-only',
    'Local preview data',
    'href="/super_admin/admins"',
  ]) {
    assert.ok(markup.includes(value), `Expected Admin details to include ${value}`)
  }
  assert.doesNotMatch(markup, /<button|<form|<img/)
})

test('Admin details show an empty state when the ID is absent from preview data', () => {
  const markup = renderPage('detail', {
    page: 'superadmin-admins',
    admins: [],
    archivedAdmins: [],
  }, 99)

  assert.match(markup, /Admin not included in this preview/)
  assert.doesNotMatch(markup, /mia\.santos|unavailable outside the local preview/)
})

test('Admin details show an unavailable state without preview data', () => {
  const markup = renderPage('detail')

  assert.match(markup, /Admin details are unavailable outside the local preview/)
  assert.equal(
    markup.match(/Admin details are unavailable outside the local preview\./g)?.length,
    1,
  )
  assert.doesNotMatch(markup, /<table|<img/)
})
