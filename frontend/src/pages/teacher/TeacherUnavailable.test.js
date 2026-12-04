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
const { default: TeacherUnavailable } = await viteServer.ssrLoadModule(
  '/src/pages/teacher/TeacherUnavailable.jsx',
)

test.after(async () => viteServer.close())

test('Teacher report route preserves the unavailable message without enabling a form', () => {
  const markup = renderToStaticMarkup(createElement(TeacherUnavailable, {
    route: {
      unavailableMessage:
        'Report history is unavailable in the approved data model.',
    },
  }))

  assert.match(markup, /role="alert"/)
  assert.match(markup, /Report history is unavailable/)
  assert.match(markup, /href="\/teacherdashboard"/)
  assert.doesNotMatch(markup, /<form|Submit Report/)
})

test('Teacher progress preview preserves the unavailable message without sample scores', () => {
  const markup = renderToStaticMarkup(createElement(TeacherUnavailable, {
    route: {
      unavailableMessage:
        'Learning progress is unavailable because no learning-score data is modeled.',
    },
  }))

  assert.match(markup, /Learning progress is unavailable/)
  assert.match(markup, /href="\/teacherdashboard"/)
  assert.doesNotMatch(markup, /Current Progress|%/)
})
