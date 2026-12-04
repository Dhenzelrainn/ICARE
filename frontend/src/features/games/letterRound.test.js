import assert from 'node:assert/strict'
import test from 'node:test'
import { createLetterRound, updateLetterRound } from './letterRound.js'

const levels = ['easy', 'medium', 'hard', 'extreme']
const answerOf = state => state.items[state.index].answer
const wrongOf = state => [...'AEIOUBZ'].find(letter => letter !== answerOf(state))
const choose = (state, letter) => updateLetterRound(state, { type: 'choose', index: state.index, letter })

test('every Letters round keeps its timer, mistake limit, answer mode, and blank position', () => {
  for (const level of levels) {
    for (const round of [1, 2, 3]) {
      let state = createLetterRound({ level, round })
      const strict = level === 'medium' && round > 1
      const seconds = { easy: 12, medium: strict ? 10 : 12, hard: 8, extreme: 5 }[level]
      const mode = level !== 'easy' || round === 1 ? 'type' : round === 2 ? 'vowels' : 'choices'
      assert.equal(state.seconds, seconds)
      assert.equal(state.mistakeLimit, strict ? 2 : 3)
      assert.equal(state.mode, mode)
      assert.equal(state.items.length, 10)
      for (const { word, display, answer, choices } of state.items) {
        const blank = display.indexOf('_')
        assert.equal(display.replace('_', answer), word)
        if (level === 'easy' && round === 1) assert.equal(blank, 0)
        if ((level === 'easy' && round === 2) || strict) assert.equal(blank, word.search(/[AEIOU]/))
        if (mode === 'vowels') assert.deepEqual(choices, ['A', 'E', 'I', 'O', 'U'])
        if (mode === 'choices') {
          assert.ok(blank > 0)
          assert.equal(new Set(choices).size, 5)
          assert.ok(choices.includes(answer))
        }
        state = choose(state, answerOf(state).toLowerCase())
        assert.equal(state.phase, 'feedback')
        state = updateLetterRound(state, { type: 'next' })
      }
      assert.equal(state.phase, 'complete')
      assert.equal(state.score, 10)
    }
  }
})

test('a wrong letter retries the same word until the mistake limit', () => {
  for (const [level, round, limit] of [['hard', 1, 3], ['medium', 2, 2]]) {
    let state = createLetterRound({ level, round })
    const wrong = [...'AEIOU'].find(letter => letter !== answerOf(state))
    for (let attempt = 1; attempt < limit; attempt++) {
      state = choose(state, wrong)
      assert.equal(state.phase, 'question')
      assert.equal(state.index, 0)
    }
    assert.equal(choose(state, wrong).phase, 'failed')
  }
})

test('Medium vowel rounds reject a non-vowel without counting a mistake', () => {
  const state = choose(createLetterRound({ level: 'medium', round: 3 }), 'B')
  assert.equal(state.mistakes, 0)
  assert.equal(state.feedback, 'Vowel lang!')
  const easy = createLetterRound({ level: 'easy', round: 1 })
  assert.equal(choose(easy, wrongOf(easy)).mistakes, 1)
})

test('running out of time fails the round', () => {
  let state = createLetterRound({ level: 'extreme', round: 2 })
  for (let second = 0; second < 5; second++) state = updateLetterRound(state, { type: 'tick', index: 0 })
  assert.equal(state.phase, 'failed')
  assert.equal(state.feedback, 'Naubos na ang oras.')
})
