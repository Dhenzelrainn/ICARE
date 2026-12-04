import assert from 'node:assert/strict'
import test from 'node:test'
import process from 'node:process'
import viteConfig from '../vite.config.js'

test('proxies approved legacy Teachers pages to Flask in development', () => {
  const config = viteConfig({ command: 'serve', mode: 'development' })

  assert.equal(
    config.server.proxy['/superadmin/archived_teachers'].target,
    process.env.ICARE_FLASK_ORIGIN || 'http://127.0.0.1:5000',
  )
  assert.equal(
    config.server.proxy['/superadmin/view_teacher'].target,
    process.env.ICARE_FLASK_ORIGIN || 'http://127.0.0.1:5000',
  )
})

test('proxies approved legacy Students pages to Flask in development', () => {
  const config = viteConfig({ command: 'serve', mode: 'development' })
  const flaskOrigin =
    process.env.ICARE_FLASK_ORIGIN || 'http://127.0.0.1:5000'

  assert.equal(config.server.proxy['/superadmin/students/archived'].target, flaskOrigin)
  assert.equal(config.server.proxy['/superadmin/students/'].target, flaskOrigin)
})

test('proxies Teacher role pages through the configured Flask origin', () => {
  const config = viteConfig({ command: 'serve', mode: 'development' })
  const flaskOrigin =
    process.env.ICARE_FLASK_ORIGIN || 'http://127.0.0.1:5000'

  assert.equal(config.server.proxy['/teacherdashboard'].target, flaskOrigin)
  assert.equal(config.server.proxy['/teacher'].target, flaskOrigin)
})

test('proxies the Student dashboard to Flask in development', () => {
  const config = viteConfig({ command: 'serve', mode: 'development' })
  const flaskOrigin =
    process.env.ICARE_FLASK_ORIGIN || 'http://127.0.0.1:5000'

  assert.equal(config.server.proxy['/Dashboard'].target, flaskOrigin)
})

test('proxies unavailable Admin pages to Flask in development', () => {
  const config = viteConfig({ command: 'serve', mode: 'development' })
  const flaskOrigin =
    process.env.ICARE_FLASK_ORIGIN || 'http://127.0.0.1:5000'

  for (const path of [
    '/admin_students_accounts',
    '/admin_enrollment',
    '/admin/view_enrollment',
    '/admin/reports',
  ]) {
    assert.equal(config.server.proxy[path].target, flaskOrigin)
  }
})

test('proxies all migrated Admin teacher document routes to Flask in development', () => {
  const config = viteConfig({ command: 'serve', mode: 'development' })
  const flaskOrigin =
    process.env.ICARE_FLASK_ORIGIN || 'http://127.0.0.1:5000'

  for (const path of [
    '/admin_teachers',
    '/admin/archived_teachers',
    '/view_teacher/',
  ]) {
    assert.equal(config.server.proxy[path].target, flaskOrigin)
  }
})

test('proxies login and logout to Flask in development', () => {
  const config = viteConfig({ command: 'serve', mode: 'development' })
  const flaskOrigin =
    process.env.ICARE_FLASK_ORIGIN || 'http://127.0.0.1:5000'

  assert.equal(config.server.proxy['/login'].target, flaskOrigin)
  assert.equal(config.server.proxy['/logout'].target, flaskOrigin)
})

test('pre-bundles dependencies used by the lazy Super Admin dashboard', () => {
  const config = viteConfig({ command: 'serve', mode: 'development' })

  assert.ok(config.optimizeDeps.include.includes('recharts'))
})

test('proxies only the exact Privacy Notice page to Flask in development', () => {
  const { proxy } = viteConfig({ command: 'serve', mode: 'development' }).server
  const key = '^/privacy-notice(?=\\?|$)'
  const pattern = new RegExp(key)

  assert.ok(proxy[key])
  assert.equal(pattern.test('/privacy-notice'), true)
  assert.equal(pattern.test('/privacy-notice/old'), false)
})
