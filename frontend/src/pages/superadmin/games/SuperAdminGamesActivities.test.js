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
const { default: SuperAdminGamesActivities } = await viteServer.ssrLoadModule(
  '/src/pages/superadmin/games/SuperAdminGamesActivities.jsx',
)
const pageSource = await readFile(
  new URL('./SuperAdminGamesActivities.jsx', import.meta.url),
  'utf8',
)
const appSource = await readFile(new URL('../../../App.jsx', import.meta.url), 'utf8')

test.after(async () => viteServer.close())

test('the catalog page is registered and renders all ten static categories', () => {
  assert.match(
    appSource,
    /gamesActivities:\s*lazy\(\s*\(\)\s*=>\s*import\('\.\/pages\/superadmin\/games\/SuperAdminGamesActivities\.jsx'\),?\s*\)/,
  )

  const markup = renderToStaticMarkup(
    createElement(SuperAdminGamesActivities),
  )

  for (const label of [
    'Colors',
    'Shapes',
    'Letters',
    'Animals',
    'Fruits &amp; Vegetables',
    'Days &amp; Months',
    'Seasons &amp; Weather',
    'Opposites',
    'Numbers',
    'Body Parts',
  ]) {
    assert.ok(markup.includes(label), `Expected catalog to include ${label}`)
  }

  assert.equal((markup.match(/<li\b/g) ?? []).length, 10)
  assert.equal((markup.match(/<img\b/g) ?? []).length, 10)
  assert.match(markup, /<h1[^>]*>Games &amp; Activities<\/h1>/)
  assert.match(markup, /The student learning area includes these categories\./)
  assert.doesNotMatch(markup, /<a\b|<button\b|<form\b|<input\b/)
  assert.doesNotMatch(pageSource, /\b(fetch|requestJson|XMLHttpRequest)\b/)
})
