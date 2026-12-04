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
const { default: SuperAdminGamified } = await viteServer.ssrLoadModule(
  '/src/pages/superadmin/games/SuperAdminGamified.jsx',
)
const appSource = await readFile(new URL('../../../App.jsx', import.meta.url), 'utf8')
const pageSource = await readFile(
  new URL('./SuperAdminGamified.jsx', import.meta.url),
  'utf8',
)
const navigationSource = await readFile(
  new URL('../../../components/shared/roleNavigation.js', import.meta.url),
  'utf8',
)

test.after(async () => viteServer.close())

const activity = {
  id: 3,
  student_id: 21,
  activity_name: 'Shape sorting',
  progress: 75,
  score: 8,
}

function renderPage(previewData = null) {
  return renderToStaticMarkup(createElement(SuperAdminGamified, { previewData }))
}

test('Activity Records uses its local preview payload and active navigation', () => {
  assert.match(
    appSource,
    /gamified: lazy\(\(\) => import\('\.\/pages\/superadmin\/games\/SuperAdminGamified\.jsx'\)\)/,
  )
  assert.match(appSource, /readPreviewData\('superadmin-gamified'\)/)
  assert.match(appSource, /gamified: 'Loading activity records\.'/)
  assert.match(
    navigationSource,
    /\{\s*label: 'Activity Records',\s*href: '\/super_admin\/gamified',\s*page: 'gamified'/,
  )
  assert.doesNotMatch(pageSource, /\b(fetch|requestJson|XMLHttpRequest)\b/)
})

test('Activity Records shows an unavailable state without local preview data', () => {
  const markup = renderPage()

  assert.match(markup, /Student activity records/)
  assert.match(markup, /unavailable outside the local preview/)
  assert.doesNotMatch(markup, /<table|Shape sorting|<form|<button/)
})

test('Activity Records shows preview activity fields without write controls', () => {
  const markup = renderPage({
    page: 'superadmin-gamified',
    activities: [activity],
  })

  for (const value of [
    'Local preview data',
    'These fixed sample records are not live system data.',
    'Student ID',
    'Activity',
    'Progress',
    'Score',
    'Shape sorting',
    '75%',
    '21',
  ]) {
    assert.ok(markup.includes(value), `Expected activity preview to include ${value}`)
  }
  assert.match(markup, /<caption[^>]*>Student activity records<\/caption>/)
  assert.match(markup, /data-slot="table"/)
  assert.match(markup, /data-slot="table-head"/)
  assert.match(markup, /data-slot="table-cell"/)
  assert.doesNotMatch(markup, /<form|<button|<input|>Action</)
})

test('Activity Records shows an empty state for a preview with no activities', () => {
  const markup = renderPage({
    page: 'superadmin-gamified',
    activities: [],
  })

  assert.match(markup, /No activity records in this preview/)
  assert.match(markup, /Local preview data/)
  assert.doesNotMatch(markup, /unavailable outside the local preview|<table/)
})
