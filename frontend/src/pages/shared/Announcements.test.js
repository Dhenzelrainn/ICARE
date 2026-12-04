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
  '../../..',
)
const viteServer = await createServer({
  root: frontendRoot,
  configFile: path.join(frontendRoot, 'vite.config.js'),
  logLevel: 'silent',
  server: { middlewareMode: true },
})
const [
  { default: Announcements },
  { default: SuperAdminAnnouncements },
  { AnnouncementEditor },
] = await Promise.all([
  viteServer.ssrLoadModule('/src/pages/shared/Announcements.jsx'),
  viteServer.ssrLoadModule('/src/pages/superadmin/announcements/SuperAdminAnnouncements.jsx'),
  viteServer.ssrLoadModule('/src/components/superadmin/announcements/AnnouncementEditor.jsx'),
])
const announcementStyles = await readFile(
  new URL('./Announcements.css', import.meta.url),
  'utf8',
)
const superAdminAnnouncementsSource = await readFile(
  new URL('../superadmin/announcements/SuperAdminAnnouncements.jsx', import.meta.url),
  'utf8',
)

test.after(async () => viteServer.close())

test('audience announcements page exposes an announced loading state', () => {
  const markup = renderToStaticMarkup(createElement(Announcements))

  assert.match(markup, /<h1[^>]*>Announcements<\/h1>/)
  assert.match(markup, /<svg[^>]*width="24"[^>]*height="24"/)
  assert.match(markup, /role="status"[^>]*>Loading published announcements/)
})

test('Super Admin page exposes management controls while the list loads', () => {
  const markup = renderToStaticMarkup(createElement(SuperAdminAnnouncements))

  assert.match(markup, /<h1[^>]*>Announcements<\/h1>/)
  assert.match(markup, /<svg[^>]*width="24"[^>]*height="24"/)
  assert.match(markup, /New announcement/)
  assert.match(markup, /announcement-primary-action/)
  assert.match(markup, /role="status"[^>]*>Loading announcements/)
})

test('announcement heading aligns the megaphone with its title', () => {
  const pages = [
    renderToStaticMarkup(createElement(Announcements)),
    renderToStaticMarkup(createElement(SuperAdminAnnouncements)),
  ]

  for (const markup of pages) {
    const titleRowStart = markup.indexOf(
      'class="announcements-page__title"',
    )
    const titleStart = markup.indexOf(
      '<h1 id="announcements-title">',
      titleRowStart,
    )
    const titleEnd = markup.indexOf('</h1>', titleStart)
    const iconStart = markup.indexOf('<svg', titleRowStart)

    assert.ok(titleRowStart >= 0)
    assert.ok(iconStart > titleRowStart && iconStart < titleStart)
    assert.ok(titleEnd > titleStart)
  }

  assert.match(
    announcementStyles,
    /\.announcements-page__title\s*\{[^}]*display:\s*flex;[^}]*align-items:\s*center;[^}]*gap:\s*var\(--space-2\);/,
  )
})

test('announcement status filter highlights hovered and selected options', () => {
  assert.match(
    superAdminAnnouncementsSource,
    /<SelectContent\s+className="announcement-management-filter__content">/,
  )
  assert.match(
    announcementStyles,
    /\.announcement-management-filter__content \[data-slot="select-item"\]:hover/,
  )
  assert.match(
    announcementStyles,
    /\.announcement-management-filter__content \[data-slot="select-item"\]\[data-highlighted\]/,
  )
  assert.match(
    announcementStyles,
    /\.announcement-management-filter__content \[data-slot="select-item"\]\[data-selected\]/,
  )
  assert.match(
    announcementStyles,
    /\.announcement-management-filter__select:hover:not\(:disabled\)[\s\S]*?background-color:\s*var\(--color-surface-hover\)/,
  )
  assert.match(
    announcementStyles,
    /\.announcement-management-filter__content \[data-slot="select-item"\]:hover,[\s\S]*?background-color:\s*var\(--color-surface-hover\)/,
  )
})

test('Super Admin announcements keep the dashboard inset on both sides', () => {
  assert.match(
    announcementStyles,
    /\.announcements-page--management\s*\{[^}]*width:\s*100%;[^}]*margin-inline:\s*0;/,
  )
})

test('announcement action buttons preserve ICARE colors and control radii', () => {
  assert.match(
    announcementStyles,
    /\.announcements-page \.announcement-primary-action\s*\{[^}]*border-radius:\s*var\(--radius-md\)\s*!important;[^}]*background-color:\s*var\(--color-primary\)\s*!important;[^}]*color:\s*var\(--color-canvas\)\s*!important;/,
  )
  assert.match(
    announcementStyles,
    /\.announcement-primary-action:hover:not\(:disabled\),[\s\S]*?\.announcement-primary-action:active:not\(:disabled\)[\s\S]*?background-color:\s*var\(--color-primary-hover\)\s*!important;/,
  )
  assert.match(
    announcementStyles,
    /\[data-slot="button"\]:focus-visible\s*\{[^}]*outline:\s*3px solid var\(--color-focus\)\s*!important;[^}]*box-shadow:\s*none\s*!important;/,
  )
  assert.match(
    announcementStyles,
    /\.announcements-page \.announcement-primary-action:disabled\s*\{[^}]*background-color:\s*var\(--color-disabled\)\s*!important;[^}]*color:\s*var\(--color-disabled-text\)\s*!important;/,
  )
  assert.match(
    announcementStyles,
    /\.announcement-management-filter__select,[\s\S]*?border-radius:\s*var\(--radius-md\)\s*!important;/,
  )
})

test('announcement editor labels content, publishing, expiration, and files', () => {
  const markup = renderToStaticMarkup(
    createElement(AnnouncementEditor, { onCancel() {}, onSaved() {} }),
  )

  assert.match(markup, /announcement-primary-action/)
  assert.match(markup, /<label[^>]*>Title/)
  assert.match(markup, /<label[^>]*>Message/)
  assert.match(markup, /Save as draft/)
  assert.match(markup, /Set an expiration time/)
  assert.match(markup, /JPG, PNG, WebP, or PDF/)
})
