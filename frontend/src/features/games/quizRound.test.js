import assert from 'node:assert/strict'
import test from 'node:test'
import { animalItems } from './animalQuestions.js'
import { createQuizRound, updateQuizRound } from './quizRound.js'

test('every Opposites and Weather round has ten items, four choices, and its original timer', () => {
  for (const game of ['opposites', 'weather']) {
    for (const [level, seconds] of [['easy', 12], ['medium', 10], ['hard', 8], ['extreme', 5]]) {
      for (const round of [1, 2, 3]) {
        let state = createQuizRound({ game, level, round })
        assert.equal(state.seconds, seconds)
        assert.equal(state.questions.length, 10)
        for (const question of state.questions) {
          assert.equal(new Set(question.options).size, 4)
          assert.ok(question.options.includes(question.answer))
          assert.equal(state.seconds, seconds)
          state = updateQuizRound(state, { type: 'choose', index: state.index, option: question.answer })
          assert.equal(state.phase, 'feedback')
          state = updateQuizRound(state, { type: 'next' })
        }
        assert.equal(state.phase, 'complete')
        assert.equal(state.score, 10)
      }
    }
  }
})

test('Opposites retries the same item while Weather advances after a wrong answer', () => {
  for (const [game, expected] of [['opposites', 'question'], ['weather', 'feedback']]) {
    const state = createQuizRound({ game, level: 'easy', round: 1 })
    const { answer, options } = state.questions[0]
    const wrong = options.find(option => option !== answer)
    const missed = updateQuizRound(state, { type: 'choose', index: 0, option: wrong })
    assert.equal(missed.phase, expected)
    assert.equal(missed.mistakes, 1)
    assert.equal(missed.index, 0)
  }
})

test('a timeout fails the round immediately without raising the mistake count', () => {
  let state = createQuizRound({ game: 'weather', level: 'extreme', round: 3 })
  for (let second = 0; second < 5; second++) {
    state = updateQuizRound(state, { type: 'tick', index: 0 })
  }
  assert.equal(state.phase, 'failed')
  assert.equal(state.mistakes, 0)
  assert.equal(state.feedback, 'Naubos na ang oras.')
})

test('Numbers rounds count ten distinct amounts within each level range', () => {
  for (const [level, max, seconds] of [['easy', 10, 12], ['medium', 20, 10], ['hard', 30, 8], ['extreme', 40, 5]]) {
    for (const [round, emoji, noun] of [[1, '🔵', 'bilog'], [2, '⭐', 'bituin'], [3, '🍎', 'mansanas']]) {
      const state = createQuizRound({ game: 'numbers', level, round })
      assert.equal(state.seconds, seconds)
      assert.equal(state.questions.length, 10)
      assert.equal(new Set(state.questions.map(question => question.answer)).size, 10)
      for (const { prompt, display, answer, options } of state.questions) {
        assert.equal(prompt, `Ilang ${noun} ang nakikita mo?`)
        assert.equal(display, emoji.repeat(answer))
        assert.equal(new Set(options).size, 4)
        assert.ok(options.includes(answer))
        assert.ok(options.every(option => option >= 1 && option <= max))
      }
    }
  }
})

test('Numbers retries a wrong answer and fails on the third mistake with its own message', () => {
  let state = createQuizRound({ game: 'numbers', level: 'hard', round: 2 })
  const { answer, options } = state.questions[0]
  const wrong = options.find(option => option !== answer)
  for (let attempt = 1; attempt < 3; attempt++) {
    state = updateQuizRound(state, { type: 'choose', index: 0, option: wrong })
    assert.equal(state.phase, 'question')
    assert.equal(state.feedback, 'Mali, subukan muli.')
  }
  state = updateQuizRound(state, { type: 'choose', index: 0, option: wrong })
  assert.equal(state.phase, 'failed')
  assert.equal(state.feedback, 'Tatlong beses ka nang nagkamali.')
})

test('Opposites keeps each round its own spoken question and praise', () => {
  for (const [level, round, opening, praise] of [
    ['easy', 2, 'Alin ang kabaligtaran ng salitang ', 'Tama! Tuloy lang.'],
    ['medium', 1, 'Medium na tayo. Alin ang kabaligtaran ng salitang ', 'Tama! Galing.'],
    ['hard', 1, 'Hard na ito. Alin ang kabaligtaran ng salitang ', 'Tama! Astig.'],
    ['extreme', 3, 'Alin ang kabaligtaran ng pariralang: ', 'Tama! Solid.'],
  ]) {
    const state = createQuizRound({ game: 'opposites', level, round })
    assert.equal(state.praise, praise)
    for (const { spoken, display } of state.questions) assert.equal(spoken, `${opening}${display}?`)
  }
})

test('every Animals round keeps its timer, mistake limit, order, and finishes with ten correct', () => {
  for (const [level, seconds, limit] of [['easy', 20, 3], ['medium', 15, 3], ['hard', 30, 2], ['extreme', 10, 1]]) {
    for (const round of [1, 2, 3]) {
      let state = createQuizRound({ game: 'animals', level, round })
      assert.equal(state.seconds, seconds)
      assert.equal(state.mistakeLimit, limit)
      assert.deepEqual(state.questions.map(question => question.display), animalItems[level][round - 1].map(row => row[0]))
      for (const { answer, options } of state.questions) {
        assert.equal(new Set(options).size, 4)
        assert.ok(options.includes(answer))
        state = updateQuizRound(state, { type: 'choose', index: state.index, option: answer })
        state = updateQuizRound(state, { type: 'next' })
      }
      assert.equal(state.phase, 'complete')
    }
  }
})

test('Animals counts a wrong answer or timeout as a mistake and fails at the limit', () => {
  const timeOut = state => {
    for (let second = state.seconds; second > 0; second--) state = updateQuizRound(state, { type: 'tick', index: state.index })
    return state
  }
  let state = timeOut(createQuizRound({ game: 'animals', level: 'hard', round: 1 }))
  assert.equal(state.phase, 'feedback')
  assert.equal(state.mistakes, 1)
  assert.equal(state.feedback, "Time's up!")
  state = timeOut(updateQuizRound(state, { type: 'next' }))
  assert.equal(state.phase, 'failed')

  const extreme = createQuizRound({ game: 'animals', level: 'extreme', round: 2 })
  const wrong = extreme.questions[0].options.find(option => option !== extreme.questions[0].answer)
  assert.equal(updateQuizRound(extreme, { type: 'choose', index: 0, option: wrong }).phase, 'failed')
  assert.equal(timeOut(extreme).phase, 'failed')
})
