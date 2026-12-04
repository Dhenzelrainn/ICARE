import assert from 'node:assert/strict'
import test from 'node:test'
import { isOwnServer } from './ports.js'

const root = 'C:\\work\\ICARE-WEB\\'

test('matches this project Vite and Flask servers', () => {
  assert.ok(isOwnServer(
    '"node" "c:\\work\\ICARE-WEB\\frontend\\node_modules\\.bin\\\\..\\vite\\bin\\vite.js" --port 5173',
    root,
  ))
  assert.ok(isOwnServer(
    '"C:\\work\\ICARE-WEB\\.venv\\Scripts\\python.exe" -m flask run --port 5000',
    root,
  ))
})

test('leaves other programs alone', () => {
  assert.equal(isOwnServer('node c:\\work\\bearly\\frontend\\node_modules\\vite\\bin\\vite.js', root), false)
  assert.equal(isOwnServer('C:\\Python\\python.exe -m flask run', root), false)
  assert.equal(isOwnServer('', root), false)
  assert.equal(isOwnServer(undefined, root), false)
})
