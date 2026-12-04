import assert from 'node:assert/strict'
import test from 'node:test'
import {
  MAX_BODY_LENGTH,
  bodyLength,
  formatPrivacyNotice,
  isNoticeState,
  isPublication,
  isVersionPage,
  needsReload,
  privacyNoticeFields,
  privacyNoticeSaveError,
  publicReadFailure,
  validateBody,
} from './privacyNotice.js'

const publication = { version: 2, published_at: '2026-12-10T12:00:00+00:00', body: 'Text' }

test('the limit counts characters the way the server does', () => {
  assert.equal(MAX_BODY_LENGTH, 20000)
  assert.equal(bodyLength('😀a\r\nb'), 4)
  assert.equal(validateBody('😀'.repeat(20000)), '')
  assert.match(validateBody('a'.repeat(20001)), /20,000/)
  assert.match(validateBody(' \n '), /Enter the notice/)
})

test('malformed responses are rejected', () => {
  assert.equal(isPublication(publication), true)
  assert.equal(isPublication({ ...publication, body: null }), false)
  assert.equal(isPublication({ ...publication, version: '2' }), false)
  assert.equal(isPublication({ ...publication, published_at: 'soon' }), false)

  const state = { revision: 0, draft_body: null, published: null }
  assert.equal(isNoticeState(state), true)
  assert.equal(isNoticeState({ ...state, draft_body: 'd', published: publication }), true)
  assert.equal(isNoticeState({ ...state, revision: '0' }), false)
  assert.equal(isNoticeState({ ...state, draft_body: 1 }), false)
  assert.equal(isNoticeState({ ...state, published: {} }), false)
  assert.equal(isNoticeState(undefined), false)

  const row = { version: 1, published_at: publication.published_at }
  assert.equal(isVersionPage({ versions: [row], next_cursor: null }), true)
  assert.equal(isVersionPage({ versions: [row], next_cursor: 1 }), true)
  assert.equal(isVersionPage({ versions: [{}], next_cursor: null }), false)
  assert.equal(isVersionPage({ versions: [row] }), false)
})

test('each action posts only its approved fields', () => {
  const context = { revision: 3, mutationId: 'm', csrf: 'c', body: '<b>x</b>', password: 'p' }
  assert.deepEqual(privacyNoticeFields({ ...context, action: 'draft' }), {
    body: '<b>x</b>', expected_revision: '3', mutation_id: 'm', csrf_token: 'c',
  })
  assert.deepEqual(privacyNoticeFields({ ...context, action: 'publish' }), {
    expected_revision: '3', mutation_id: 'm', password: 'p', csrf_token: 'c',
  })
})

test('only a clear rejection keeps the intent; anything else reloads', () => {
  for (const status of [400, 403, 413, 429]) assert.equal(needsReload({ status }), false)
  for (const status of [401, 409, 503, undefined]) assert.equal(needsReload({ status }), true)
  assert.equal(privacyNoticeSaveError({ status: 409, message: 'Changed.' }), 'Changed.')
  assert.match(privacyNoticeSaveError({ status: 503 }), /could not be confirmed/)
  assert.match(privacyNoticeSaveError({ status: 401 }), /session ended/)
})

test('the public read separates not published from unavailable', () => {
  assert.equal(publicReadFailure({ status: 404 }), 'unpublished')
  assert.equal(publicReadFailure({ status: 503 }), 'unavailable')
  assert.equal(publicReadFailure(new Error('offline')), 'unavailable')
})

test('activity details describe versions without any text', () => {
  assert.equal(formatPrivacyNotice(null), null)
  assert.equal(formatPrivacyNotice({ revision: 0, sha256: null }), 'No draft')
  assert.equal(formatPrivacyNotice({ revision: 1, sha256: 'a' }), 'Draft revision 1')
  assert.equal(formatPrivacyNotice({ action: 'draft_saved', revision: 2 }), 'Draft saved (revision 2)')
  assert.equal(formatPrivacyNotice({ version: null, revision: 1 }), 'Not published')
  assert.equal(formatPrivacyNotice({ version: 1, revision: 2 }), 'Version 1')
  assert.equal(formatPrivacyNotice({ action: 'published', version: 2, revision: 3 }), 'Published version 2')
})
