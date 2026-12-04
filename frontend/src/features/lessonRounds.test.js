import assert from 'node:assert/strict'
import test from 'node:test'
import { getGameMenu, readMenuChoices } from './gameMenus.js'
import { saveRoundWin } from './gameProgress.js'
import { createQuizRound, updateQuizRound } from './quizRound.js'

const levels = ['easy', 'medium', 'hard', 'extreme']
const stems = { animals: 'animals', fruitsveg: 'fruits', daysmonths: 'days', bodyparts: 'body' }

const answer = state => updateQuizRound(state, { type: 'choose', index: state.index, option: state.questions[state.index].answer })
const miss = state => {
  const { options, answer: right } = state.questions[state.index]
  return updateQuizRound(state, { type: 'choose', index: state.index, option: options.find(option => option !== right) })
}
const next = state => updateQuizRound(state, { type: 'next' })

test('every Fruits, Days and Body Parts round has ten four-choice items and can be won', () => {
  for (const game of ['fruitsveg', 'daysmonths', 'bodyparts']) {
    for (const level of levels) {
      for (const round of [1, 2, 3]) {
        let state = createQuizRound({ game, level, round })
        assert.equal(state.questions.length, 10)
        for (const question of state.questions) {
          assert.equal(new Set(question.options).size, 4, `${game} ${level} ${round} ${question.answer}`)
          assert.ok(question.options.includes(question.answer))
          assert.ok(question.prompt)
          state = next(answer(state))
        }
        assert.equal(state.phase, 'complete')
      }
    }
  }
})

test('timers and mistake limits follow each level', () => {
  const expected = {
    fruitsveg: [[null, null], [15, 2], [10, 1], [10, 1]],
    daysmonths: [[20, 3], [15, 3], [10, 1], [10, 1]],
    bodyparts: [[20, 3], [20, 3], [10, 1], [10, 0]],
  }
  for (const [game, rules] of Object.entries(expected)) {
    levels.forEach((level, position) => {
      const state = createQuizRound({ game, level, round: 1 })
      assert.deepEqual([state.seconds, state.mistakeLimit], rules[position], `${game} ${level}`)
    })
  }
})

test('a retry level repeats the item and fails past its allowance', () => {
  let state = miss(createQuizRound({ game: 'daysmonths', level: 'hard', round: 1 }))
  assert.equal(state.phase, 'feedback')
  state = next(state)
  assert.equal(state.index, 0)
  assert.equal(state.seconds, 10)
  assert.equal(miss(state).phase, 'failed')
  for (const [game, level] of [['bodyparts', 'hard'], ['bodyparts', 'extreme'], ['fruitsveg', 'hard'], ['fruitsveg', 'extreme']]) {
    assert.equal(miss(createQuizRound({ game, level, round: 2 })).phase, 'failed')
  }
})

test('Easy Fruits has no timer or limit and moves past mistakes', () => {
  let state = createQuizRound({ game: 'fruitsveg', level: 'easy', round: 1 })
  assert.equal(updateQuizRound(state, { type: 'tick', index: 0 }), state)
  while (state.phase !== 'complete') state = next(miss(state))
  assert.equal(state.mistakes, 10)
})

test('winning every round in order unlocks every menu', () => {
  const storage = new Map()
  globalThis.window = {
    localStorage: { getItem: key => storage.get(key) ?? null, setItem: (key, value) => storage.set(key, value) },
  }
  for (const [game, stem] of Object.entries(stems)) {
    for (const level of levels) {
      const difficulty = readMenuChoices(getGameMenu(`/${game}`))[levels.indexOf(level)]
      assert.equal(difficulty.locked, false, `${game} ${level}`)
      for (const round of [1, 2, 3]) {
        const menu = getGameMenu(`/${game}/${level}${stem}.html`)
        assert.equal(readMenuChoices(menu)[round - 1].locked, false, `${game} ${level} r${round}`)
        saveRoundWin(game, level, round)
      }
    }
  }
  delete globalThis.window
})
