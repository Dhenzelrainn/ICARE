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
const page = await viteServer.ssrLoadModule('/src/pages/shared/EnrollmentFollowUp.jsx')

test.after(async () => viteServer.close())

const row = {
  reference: 'ENR-1', child_name: 'Synthetic Child', birth_date: '2023-01-15',
  guardian_name: 'Synthetic Guardian', missing_documents: 4,
}
const render = (props) => renderToStaticMarkup(
  createElement(page.FollowUpResults, { applications: [row], onSelect() {}, ...props }),
).replaceAll('<!-- -->', '')

test('A guardian row shows the child, birth date and missing count', () => {
  const markup = render()
  assert.match(markup, /Synthetic Child/)
  assert.match(markup, /Born January 15, 2023/)
  assert.match(markup, /4 missing/)
  assert.match(markup, /Select<span class="sr-only"> Synthetic Child<\/span>/)
  assert.doesNotMatch(markup, /Synthetic Guardian/)
})

test('A Teacher row shows the guardian instead of the birth date', () => {
  const markup = render({ assisted: true })
  assert.match(markup, /Guardian: Synthetic Guardian/)
  assert.doesNotMatch(markup, /Born/)
})

test('An empty list says why', () => {
  assert.match(
    render({ applications: [] }),
    /No application is waiting for documents under this email\./,
  )
  assert.match(
    render({ applications: [], assisted: true }),
    /No application matches this name and date of birth\./,
  )
})

test('Neither path asks for a reference number', () => {
  for (const assisted of [false, true]) {
    const markup = renderToStaticMarkup(createElement(page.default, { assisted }))
    // The reference is still shown for a chosen application, never asked for.
    assert.doesNotMatch(markup, /follow-up-reference/)
  }
})
