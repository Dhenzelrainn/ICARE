import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import test from 'node:test'

const sidebar = await readFile(new URL('./sidebar.jsx', import.meta.url), 'utf8')

test('mobile sidebar forwards its custom class to the sheet content', () => {
  const mobileSheet = sidebar.match(
    /<SheetContent([\s\S]*?)side=\{side\}/,
  )?.[1]

  assert.ok(mobileSheet, 'mobile sheet content should be present')
  assert.match(mobileSheet, /className=\{cn\([\s\S]*?\bclassName\b/)
})
