import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import path from 'node:path'
import test from 'node:test'
import { fileURLToPath } from 'node:url'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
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
const { PrivacyNoticeSettings } = await viteServer.ssrLoadModule(
  '/src/pages/superadmin/settings/PrivacyNoticeSettings.jsx',
)
const { unsavedNotice, warnBeforeLeaving } = await viteServer.ssrLoadModule(
  '/src/features/shared/privacyNotice.js',
)
const { PrivacyNoticeText } = await viteServer.ssrLoadModule(
  '/src/components/shared/PrivacyNoticeText.jsx',
)
const source = await readFile(
  new URL('./PrivacyNoticeSettings.jsx', import.meta.url),
  'utf8',
)

test.after(async () => viteServer.close())

const published = {
  version: 2, published_at: '2026-12-10T12:00:00+00:00', body: 'Published text',
}
const render = (initialResult) => renderToStaticMarkup(
  createElement(PrivacyNoticeSettings, { initialResult }),
)
const ready = (data) => render({
  state: 'ready',
  data: { revision: 1, draft_body: null, published: null, ...data },
})

test('announces loading and an unavailable store with a retry', () => {
  assert.match(render(), /role="status"[^>]*>Loading the Privacy Notice/)

  const markup = render({ state: 'unavailable', data: null })
  assert.match(markup, /Privacy Notice is unavailable/)
  assert.match(markup, />Try again</)
  assert.doesNotMatch(markup, /textarea/)
})

test('an empty notice offers a labelled editor and cannot be published', () => {
  const markup = ready({})

  assert.match(markup, />Not published</)
  assert.match(markup, /<label[^>]*for="privacy-notice-body"/)
  assert.match(markup, /<textarea[^>]*id="privacy-notice-body"/)
  assert.match(markup, /0 \/ 20,000 characters/)
  assert.match(markup, /<button[^>]*disabled=""[^>]*>Save draft/)
  assert.doesNotMatch(markup, />Publish<\/button>/)
  assert.match(markup, /Save a draft before publishing\./)
})

test('a saved draft can be published and starts the editor', () => {
  const markup = ready({ draft_body: 'Draft text', published })

  assert.match(markup, />Draft saved</)
  assert.match(markup, /Version 2 published December 10, 2026/)
  assert.match(markup, />Draft text<\/textarea>/)
  assert.match(markup, /<button[^>]*audit-retention-primary-action[^>]*>Publish<\/button>/)
  assert.doesNotMatch(markup, />Save draft<\/button>|before publishing/)
})

test('without a draft the editor starts from the published text', () => {
  const markup = ready({ published })

  assert.match(markup, />Published</)
  assert.match(markup, />Published text<\/textarea>/)
  assert.match(markup, /<button[^>]*audit-retention-primary-action[^>]*>Save draft<\/button>/)
  assert.doesNotMatch(markup, />Publish<\/button>/)
})

test('the shared notice presentation shows markup as text', () => {
  const markup = renderToStaticMarkup(
    createElement(PrivacyNoticeText, { body: '<script>x</script>\n<b>y</b>' }),
  )

  assert.match(markup, /&lt;script&gt;/)
  assert.doesNotMatch(markup, /<script>|<b>/)
  assert.doesNotMatch(source, /dangerouslySetInnerHTML/)
  assert.match(source, /<PrivacyNoticeText/)
})

test('unsaved text survives leaving the section and blocks leaving the page', () => {
  let prevented = 0
  const event = { preventDefault: () => { prevented += 1 } }

  warnBeforeLeaving(event)
  assert.equal(prevented, 0)

  unsavedNotice.text = 'Typed but not saved'
  try {
    warnBeforeLeaving(event)
    assert.equal(prevented, 1)
    assert.match(ready({ published }), />Typed but not saved<\/textarea>/)
  } finally {
    unsavedNotice.text = null
  }
})

test('publishing confirms with a password and warns about the public change', () => {
  assert.match(source, /type="password"/)
  assert.match(source, /autoComplete="current-password"/)
  assert.match(source, /replaces the public notice/)
  assert.match(source, /'\/api\/superadmin\/settings\/privacy-notice'/)
  assert.match(ready({}), /<h4[^>]*>Version history/)
  assert.doesNotMatch(source, /accept|notify/i)
})
