import assert from 'node:assert/strict'
import test from 'node:test'
import { completeColorRound, getColorMenu } from './colorMenus.js'
import { readRoundProgress } from './gameProgress.js'
import { readMenuChoices } from './gameMenus.js'

test('Colors menus keep their existing paths and unlock requirements', () => {
  assert.equal(getColorMenu('/colors').back, '/Dashboard')
  assert.deepEqual(
    getColorMenu('/colors').choices.map(({ href, prerequisite }) => [href, prerequisite]),
    [
      ['/colors/easycolors', null],
      ['/colors/mediumcolors', ['easy', 'r3']],
      ['/colors/hardcolors', ['medium', 'r3']],
      ['/colors/extremecolors', ['hard', 'r3']],
    ],
  )
  for (const [level, previous] of [
    ['easy', null], ['medium', 'easy'], ['hard', 'medium'], ['extreme', 'hard'],
  ]) {
    const menu = getColorMenu(`/colors/${level}colors`)
    assert.equal(menu.back, '/colors')
    assert.deepEqual(
      menu.choices.map(({ href, prerequisite }) => [href, prerequisite]),
      [
        [level === 'easy' ? '/colors/easy/1' : `/colors/${level}_round1`, previous && [previous, 'r3']],
        [level === 'easy' ? '/colors/easy/2' : `/colors/${level}_round2`, [level, 'r1']],
        [level === 'easy' ? '/colors/easy/3' : `/colors/${level}_round3`, [level, 'r2']],
      ],
    )
  }
  assert.equal(getColorMenu('/colors/easy/1'), null)
})

test('repairs saved progress without discarding previously completed rounds', (t) => {
  let stored = '{"easy":{"r1":true,"r2":"true","r3":true},"medium":null,"extra":42}'
  let writtenKey
  globalThis.window = {
    localStorage: {
      getItem: () => stored,
      setItem(key, value) {
        writtenKey = key
        stored = value
      },
    },
  }
  t.after(() => { delete globalThis.window })

  assert.deepEqual(readRoundProgress('colorProgress').easy, { r1: true, r2: false, r3: true })
  readMenuChoices(getColorMenu('/colors'), true)
  assert.equal(writtenKey, 'colorProgress')
  const repaired = JSON.parse(stored)
  assert.deepEqual(repaired.easy, { r1: true, r2: false, r3: true })
  assert.deepEqual(repaired.medium, { r1: false, r2: false, r3: false })
  assert.equal(repaired.extra, 42)

  completeColorRound('easy', 2)
  assert.deepEqual(JSON.parse(stored).easy, { r1: true, r2: true, r3: true })
})
