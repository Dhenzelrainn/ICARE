import assert from 'node:assert/strict'
import test from 'node:test'
import { getGameMenu, readMenuChoices } from './gameMenus.js'

test('preserves existing clean and .html URLs without matching gameplay as menus', () => {
  for (const [category, stem, extension] of [
    ['shapes', 'shapes', ''], ['letters', 'letters', ''], ['animals', 'animals', '.html'],
    ['bodyparts', 'body', '.html'], ['daysmonths', 'days', '.html'], ['fruitsveg', 'fruits', '.html'],
    ['numbers', 'numbers', '.html'], ['opposites', 'opp', '.html'], ['weather', 'weather', '.html'],
  ]) {
    const difficultyMenu = getGameMenu(`/${category}`)
    assert.equal(difficultyMenu.choices.length, 4)
    for (const [index, level] of ['easy', 'medium', 'hard', 'extreme'].entries()) {
      const levelPath = `/${category}/${level}${stem}`
      assert.equal(difficultyMenu.choices[index].href, `${levelPath}${extension}`)
      const menu = getGameMenu(`${levelPath}${extension}`)
      assert.equal(menu.back, `/${category}`)
      const paths = [1, 2, 3].map(round => `${levelPath}_r${round}${extension}`)
      assert.deepEqual(menu.choices.map(({ href }) => href), paths)
      for (const path of paths) assert.equal(getGameMenu(path), undefined)
    }
  }
})

test('reads nested, flat, and difficulty-flag storage for unlocking', (t) => {
  const storage = new Map([
    ['animalProgress', '{"easy":{"r3":true},"medium":{"r1":true}}'],
    ['bodypartsProgress', '{"medium":true,"hard":true}'],
    ['easybody_r1_done', 'true'],
    ['easybody_r2_done', 'false'],
    ['hardbody_r3_done', 'true'],
    ['mediumdays_r1_done', 'yes'],
    ['shapesProgress', '{"medium":{"r3":false},"hard":{"r1":true,"r2":true,"r3":true}}'],
  ])
  globalThis.window = {
    localStorage: {
      getItem: key => storage.get(key) ?? null,
      setItem: (key, value) => storage.set(key, value),
    },
  }
  t.after(() => { delete globalThis.window })

  const locks = path => readMenuChoices(getGameMenu(path), true).map(({ locked }) => locked)
  assert.deepEqual(locks('/animals'), [false, false, true, true])
  assert.deepEqual(locks('/animals/mediumanimals.html'), [false, false, true])
  assert.deepEqual(locks('/bodyparts'), [false, false, false, true])
  assert.deepEqual(locks('/bodyparts/easybody.html'), [false, false, true])
  assert.deepEqual(locks('/bodyparts/extremebody.html'), [false, true, true])
  assert.deepEqual(locks('/daysmonths/mediumdays.html'), [false, false, true])
  assert.deepEqual(locks('/shapes/hardshapes'), [true, true, true])
  assert.deepEqual(JSON.parse(storage.get('shapesProgress')).hard, { r1: false, r2: false, r3: false })
})
