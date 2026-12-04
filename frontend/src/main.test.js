import assert from 'node:assert/strict'
import test from 'node:test'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { createServer } from 'vite'

const frontendRoot = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  '..',
)

test('Flask-hosted React entry installs the Vite refresh preamble', async () => {
  const server = await createServer({
    root: frontendRoot,
    configFile: path.join(frontendRoot, 'vite.config.js'),
    logLevel: 'silent',
    server: { middlewareMode: true },
  })

  try {
    const transformed = await server.transformRequest('/src/main.jsx')
    assert.match(
      transformed?.code ?? '',
      /import "\/@id\/__x00__@vitejs\/plugin-react\/preamble"/,
    )
  } finally {
    await server.close()
  }
})
