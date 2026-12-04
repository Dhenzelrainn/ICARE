import assert from 'node:assert/strict'
import test from 'node:test'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import path from 'node:path'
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
const { default: StudentDashboard } = await viteServer.ssrLoadModule(
  '/src/pages/student/StudentDashboard.jsx',
)

test.after(async () => viteServer.close())

const readyPreview = {
  readState: 'ready',
  student: { first_name: 'Ava', last_name: 'Reyes' },
}

function renderDashboard(previewData) {
  return renderToStaticMarkup(
    createElement(StudentDashboard, { previewData }),
  )
}

test('Student dashboard keeps the ten existing game destinations and profile dialog', () => {
  const markup = renderDashboard(readyPreview)
  const gameList = markup.slice(
    markup.indexOf('<ul class="student-game-grid">'),
    markup.indexOf('</ul>') + '</ul>'.length,
  )

  assert.deepEqual(
    Array.from(gameList.matchAll(/href="([^"]+)"/g), ([, href]) => href),
    [
      '/colors',
      '/shapes',
      '/letters',
      '/animals',
      '/fruitsveg',
      '/daysmonths',
      '/weather',
      '/opposites',
      '/numbers',
      '/bodyparts',
    ],
  )
  assert.match(markup, /<h1[^>]*>Pick a game<\/h1>/)
  assert.match(markup, /Hi, <strong>Ava<\/strong>\./)
  assert.match(markup, /<dialog[^>]*aria-labelledby="student-profile-title"/)
  assert.match(markup, /Ava Reyes/)
  assert.match(markup, /Only your name is available in this view\./)
  assert.match(markup, /Close profile/)
  assert.doesNotMatch(markup, /Guardian|Mother|Father|Progress|Score/)
})

test('Student dashboard preserves empty and error read states without game links', () => {
  const emptyMarkup = renderDashboard({
    readState: 'empty',
    student: null,
  })
  const errorMarkup = renderDashboard({
    readState: 'error',
    student: null,
  })

  assert.match(emptyMarkup, /role="status"/)
  assert.match(emptyMarkup, /No student record is linked to this account\./)
  assert.doesNotMatch(emptyMarkup, /student-game-grid|studentProfileDialog/)

  assert.match(errorMarkup, /role="alert"/)
  assert.match(errorMarkup, /Student information is unavailable right now\./)
  assert.doesNotMatch(errorMarkup, /student-game-grid|studentProfileDialog/)
})
