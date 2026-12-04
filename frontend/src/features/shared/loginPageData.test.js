import assert from 'node:assert/strict'
import test from 'node:test'
import { readLoginPageData } from './loginPageData.js'

function createDocument({ csrfToken, messagesText }) {
  return {
    querySelector(selector) {
      assert.equal(selector, 'meta[name="csrf-token"]')
      return csrfToken === undefined ? null : { content: csrfToken }
    },
    getElementById(id) {
      assert.equal(id, 'icare-login-messages')
      return messagesText === undefined
        ? null
        : { textContent: messagesText }
    },
  }
}

test('reads the CSRF token and string flash messages from the host document', () => {
  const data = readLoginPageData(
    createDocument({
      csrfToken: 'csrf-token-value',
      messagesText: '[["error","Invalid username or password."]]',
    }),
  )

  assert.deepEqual(data, {
    csrfToken: 'csrf-token-value',
    messages: [['error', 'Invalid username or password.']],
  })
})

test('ignores missing and malformed login context without inventing messages', () => {
  assert.deepEqual(readLoginPageData(createDocument({})), {
    csrfToken: '',
    messages: [],
  })
  assert.deepEqual(
    readLoginPageData(
      createDocument({
        csrfToken: 'csrf-token-value',
        messagesText: '{"error":"not an array"}',
      }),
    ),
    { csrfToken: 'csrf-token-value', messages: [] },
  )
})

test('drops flash entries that do not have string categories and messages', () => {
  const data = readLoginPageData(
    createDocument({
      csrfToken: 'csrf-token-value',
      messagesText: '[["info","Signed out"],[1,"bad"],["error",null],null]',
    }),
  )

  assert.deepEqual(data.messages, [['info', 'Signed out']])
})
