import assert from 'node:assert/strict'
import test from 'node:test'
import { createShapeRound, makeShapeQuestion, updateShapeRound } from './shapeRound.js'

test('Easy keeps the same question and running timer after a wrong guess', () => {
  let state = createShapeRound({ level: 'easy', round: 1 })
  const { target, options } = state.question
  assert.deepEqual(target, ['WHITE CIRCLE', '⚪'])
  assert.equal(options.length, 4)
  const wrong = options.find(([name]) => name !== target[0])
  state = updateShapeRound(state, { type: 'choose', index: 0, name: wrong[0] })
  assert.equal(state.phase, 'question')
  assert.equal(state.mistakes, 1)
  assert.equal(state.question.target, target)
  state = updateShapeRound(state, { type: 'tick', index: 0 })
  assert.equal(state.seconds, 14)
})

test('fixed-length rounds use their original timers and mistake limits', () => {
  for (const [level, seconds, maxMistakes] of [['easy', 15, 3], ['medium', 12, 2], ['hard', 6, 2]]) {
    let state = createShapeRound({ level, round: 3 })
    assert.equal(state.seconds, seconds)
    for (let mistakes = 0; mistakes < maxMistakes; mistakes++) {
      const wrong = state.question.options.find(([name]) => name !== state.question.target[0])
      state = updateShapeRound(state, { type: 'choose', index: state.index, name: wrong[0] })
      if (state.phase === 'feedback') {
        const question = makeShapeQuestion({ level, round: 3 }, state.index + 1)
        state = updateShapeRound(state, { type: 'next', question })
      }
    }
    assert.equal(state.phase, 'failed')
  }
})

test('Extreme proceeds without Next and records a completed attempt even after timing out', () => {
  const config = { level: 'extreme', round: 1 }
  let state = createShapeRound(config)
  assert.equal(state.question.options.length, 12)
  const question = makeShapeQuestion(config, 1)
  state = updateShapeRound(state, { type: 'choose', index: 0, name: state.question.target[0], question })
  assert.equal(state.phase, 'question')
  assert.equal(state.score, 1)
  assert.equal(state.seconds, 4)
  for (let second = 0; second < 4; second++) {
    state = updateShapeRound(state, { type: 'tick', index: 1 })
  }
  assert.equal(state.phase, 'complete')
  assert.equal(state.mistakes, 0)
})
