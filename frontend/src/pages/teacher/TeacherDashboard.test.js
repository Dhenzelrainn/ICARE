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
const { default: TeacherDashboard } = await viteServer.ssrLoadModule(
  '/src/pages/teacher/TeacherDashboard.jsx',
)

test.after(async () => viteServer.close())

test('Teacher dashboard renders only the assigned-student count and existing unavailable states', () => {
  const markup = renderToStaticMarkup(createElement(TeacherDashboard, {
    previewData: {
      page: 'teacher-dashboard',
      state: 'ready',
      totalStudents: 2,
    },
  }))

  assert.match(markup, /<h1[^>]*>Teacher Dashboard<\/h1>/)
  assert.match(markup, /Students assigned today/)
  assert.match(markup, />2</)
  assert.match(markup, /Learning scores are unavailable in the approved data model\./)
  assert.match(markup, /Report history is unavailable in the approved data model\./)
  assert.match(markup, /href="\/teacher\/attendance\/calendar"/)
  assert.match(markup, /href="\/teacher\/students"/)
  assert.doesNotMatch(markup, /preview/i)
})
