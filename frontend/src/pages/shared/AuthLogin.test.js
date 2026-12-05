import assert from 'node:assert/strict'
import path from 'node:path'
import test from 'node:test'
import { fileURLToPath } from 'node:url'
import React from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { createServer } from 'vite'

const frontendRoot = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  '../../..',
)

test('login presentation preserves the Flask form contract and accessible messages', async () => {
  const server = await createServer({
    root: frontendRoot,
    configFile: path.join(frontendRoot, 'vite.config.js'),
    logLevel: 'silent',
    server: { middlewareMode: true },
  })

  try {
    const { AuthLogin } = await server.ssrLoadModule(
      '/src/pages/shared/AuthLogin.jsx',
    )
    const html = renderToStaticMarkup(
      React.createElement(AuthLogin, {
        csrfToken: 'csrf-token-value',
        messages: [
          ['error', 'Invalid username or password.'],
          ['success', 'Signed out successfully'],
        ],
      }),
    )

    assert.match(html, /<main class="login-layout">/)
    assert.match(html, /<h1 id="login-title">Welcome back!<\/h1>/)
    assert.match(
      html,
      /<form(?=[^>]*action="\/login")(?=[^>]*method="post")(?=[^>]*class="login-form")[^>]*>/,
    )
    assert.match(
      html,
      /<input type="hidden" name="csrf_token" value="csrf-token-value"\/>/,
    )
    assert.match(
      html,
      /<label[^>]*for="username"[^>]*>Username<\/label>[\s\S]*?name="username"/,
    )
    assert.match(
      html,
      /<label[^>]*for="password"[^>]*>Password<\/label>[\s\S]*?name="password"/,
    )
    assert.match(html, /autoComplete="username"/)
    assert.match(html, /autoComplete="current-password"/)
    assert.match(html, /aria-label="Show password"/)
    assert.match(html, /aria-pressed="false"/)
    assert.match(html, /role="alert" aria-live="assertive"/)
    // Notices that are not errors become toasts, so they are not in the card.
    assert.doesNotMatch(html, /Signed out successfully/)
    assert.match(html, /Manage attendance, enrollment, and parent updates/)
    assert.match(html, /alt="iCARE Daycare Management System"/)
  } finally {
    await server.close()
  }
})

test('login links the public Privacy Notice outside the sign-in form', async () => {
  const server = await createServer({
    root: frontendRoot,
    configFile: path.join(frontendRoot, 'vite.config.js'),
    logLevel: 'silent',
    server: { middlewareMode: true },
  })

  try {
    const { AuthLogin } = await server.ssrLoadModule('/src/pages/shared/AuthLogin.jsx')
    const html = renderToStaticMarkup(React.createElement(AuthLogin, { csrfToken: 't' }))
    const afterForm = html.slice(html.indexOf('</form>'))

    assert.match(
      afterForm,
      /<a class="login-privacy" href="\/privacy-notice"><svg[^>]*aria-hidden="true"[\s\S]*?<span>Privacy Notice<\/span><\/a>/,
    )
    assert.match(html, /<a href="\/enroll">[\s\S]*?Apply for enrollment[\s\S]*?<\/a>/)
  } finally {
    await server.close()
  }
})
