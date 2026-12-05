import assert from 'node:assert/strict'
import path from 'node:path'
import test from 'node:test'
import { fileURLToPath } from 'node:url'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { createServer } from 'vite'

const frontendRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..')
const viteServer = await createServer({
  root: frontendRoot,
  configFile: path.join(frontendRoot, 'vite.config.js'),
  logLevel: 'silent',
  server: { middlewareMode: true },
})
const { StepList, StepProgress } = await viteServer.ssrLoadModule('/src/pages/shared/EnrollmentSteps.jsx')

test.after(async () => viteServer.close())

const render = (component, current) => renderToStaticMarkup(createElement(component, { current }))
const count = (markup, pattern) => (markup.match(pattern) ?? []).length

test('Steps before the current one are done, later ones are not', () => {
  const markup = render(StepList, 1)
  assert.equal(count(markup, /class="is-done"/g), 1)
  assert.equal(count(markup, /aria-current="step"/g), 1)
  assert.equal(count(markup, /class="is-todo"/g), 3)
})

test('A sent application marks every step done and keeps the count at 5 of 5', () => {
  assert.equal(count(render(StepList, 5), /class="is-done"/g), 5)
  assert.match(render(StepProgress, 5).replaceAll('<!-- -->', ''), /Step 5 of 5/)
  assert.equal(count(render(StepProgress, 1), /is-filled/g), 2)
})
