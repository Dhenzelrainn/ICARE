import assert from 'node:assert/strict'
import test from 'node:test'
import { createServer } from 'vite'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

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
const {
  getInitialRetentionDays,
  isRetentionReviewDisabled,
  parseRetentionDays,
} = await viteServer.ssrLoadModule('/src/features/superadmin/settings/settingsAudit.js')

test.after(async () => viteServer.close())

test('retention input accepts only whole days in the approved inclusive range', () => {
  assert.equal(parseRetentionDays('180'), 180)
  assert.equal(parseRetentionDays('1095'), 1095)
  assert.equal(parseRetentionDays('365'), 365)
  assert.equal(parseRetentionDays('179'), null)
  assert.equal(parseRetentionDays('1096'), null)
  assert.equal(parseRetentionDays('180.5'), null)
  assert.equal(parseRetentionDays(''), null)
  assert.equal(parseRetentionDays(true), null)
})

test('pending policy is the editable target, otherwise use the active period', () => {
  assert.equal(
    getInitialRetentionDays({ active_days: 365, pending_days: 180 }),
    180,
  )
  assert.equal(
    getInitialRetentionDays({ active_days: 365, pending_days: null }),
    365,
  )
  assert.equal(getInitialRetentionDays(null), 365)
})

test('retention review is disabled for invalid, unchanged, or busy states', () => {
  const activePolicy = { active_days: 365, pending_days: null }
  const pendingPolicy = { active_days: 365, pending_days: 180 }

  assert.equal(isRetentionReviewDisabled(activePolicy, null), true)
  assert.equal(isRetentionReviewDisabled(activePolicy, 365), true)
  assert.equal(isRetentionReviewDisabled(activePolicy, 180), false)
  assert.equal(isRetentionReviewDisabled(pendingPolicy, 180), true)
  assert.equal(isRetentionReviewDisabled(pendingPolicy, 365), false)
  assert.equal(isRetentionReviewDisabled(activePolicy, 180, true), true)
  assert.equal(isRetentionReviewDisabled(null, 180), true)
})
