import assert from 'node:assert/strict'
import test from 'node:test'
import { createColorRound, updateColorRound } from './colorRound.js'

test('each Colors question has one correct color and three distinct alternatives', () => {
  const { questions } = createColorRound()
  assert.deepEqual(questions.map(({ target }) => target), [
    'red', 'blue', 'green', 'yellow', 'orange', 'purple', 'pink', 'brown', 'black', 'white',
  ])
  for (const { target, options } of questions) {
    const names = options.map(({ name }) => name)
    assert.equal(new Set(names).size, 4)
    assert.ok(names.includes(target))
  }
})

test('Easy Rounds 2 and 3 preserve their own colors in order', () => {
  const { questions: secondRound } = createColorRound({ round: 2 })
  const { questions: thirdRound } = createColorRound({ round: 3 })
  assert.deepEqual(secondRound.map(({ target }) => target), [
    'maroon', 'navy', 'lime', 'cyan', 'violet', 'beige', 'teal', 'magenta', 'gray', 'gold',
  ])
  assert.deepEqual(thirdRound.map(({ target }) => target), [
    'teal', 'olive', 'coral', 'indigo', 'mint', 'rust', 'silver', 'olivegreen', 'peach', 'plum',
  ])
})

test('the ten-item round scores each question only once and resets its timer on Next', () => {
  let state = createColorRound()
  for (const { target } of state.questions) {
    assert.equal(state.seconds, 20)
    assert.equal(state.phase, 'question')
    state = updateColorRound(state, { type: 'choose', name: target })
    assert.equal(state.feedback, 'Tama!')
    assert.equal(updateColorRound(state, { type: 'choose', name: target }), state)
    state = updateColorRound(state, { type: 'next' })
  }
  assert.equal(state.phase, 'complete')
  assert.equal(state.score, 10)
  assert.equal(state.mistakes, 0)
})

test('a timeout counts once and the third mistake ends the round', () => {
  let state = createColorRound()
  for (let second = 0; second < 20; second++) {
    state = updateColorRound(state, { type: 'tick', index: 0 })
  }
  assert.equal(state.seconds, 0)
  assert.equal(state.feedback, "Time's up!")
  assert.equal(state.mistakes, 1)
  assert.equal(updateColorRound(state, { type: 'tick', index: 0 }), state)
  for (let mistake = 0; mistake < 2; mistake++) {
    state = updateColorRound(state, { type: 'next' })
    assert.equal(updateColorRound(state, { type: 'tick', index: 0 }), state)
    const { target, options } = state.questions[state.index]
    const wrong = options.find(({ name }) => name !== target)
    state = updateColorRound(state, { type: 'choose', name: wrong.name })
  }
  assert.equal(state.mistakes, 3)
  assert.equal(state.phase, 'complete')
})

test('Medium uses its own palettes and all three rounds have a 15-second timer', () => {
  const expected = [
    ['crimson', 'royal blue', 'forest green', 'sunflower', 'aqua', 'plum', 'tan', 'charcoal', 'sky blue', 'salmon'],
    ['burgundy', 'indigo', 'mint', 'amber', 'turquoise', 'lavender', 'sand', 'slate', 'peach', 'olive'],
    ['teal', 'olive', 'coral', 'indigo', 'mint', 'rust', 'silver', 'olivegreen', 'peach', 'plum'],
  ]
  for (const [index, targets] of expected.entries()) {
    const state = createColorRound({ level: 'medium', round: index + 1 })
    assert.equal(state.seconds, 15)
    assert.deepEqual(state.questions.map(({ target }) => target), targets)
  }
})

test('Medium counts a timeout as a mistake and fails without completing on the third mistake', () => {
  let state = createColorRound({ level: 'medium' })
  for (let second = 0; second < 15; second++) {
    state = updateColorRound(state, { type: 'tick', index: 0 })
  }
  assert.equal(state.feedback, 'Ubos na ang oras!')
  assert.equal(state.mistakes, 1)

  for (let mistake = 0; mistake < 2; mistake++) {
    state = updateColorRound(state, { type: 'next' })
    assert.equal(state.seconds, 15)
    const { target, options } = state.questions[state.index]
    state = updateColorRound(state, { type: 'choose', name: options.find(({ name }) => name !== target).name })
  }
  assert.equal(state.phase, 'failed')
  assert.equal(updateColorRound(state, { type: 'next' }), state)
})

test('Hard uses three distinct orderings of colors with 10 seconds per item', () => {
  const expected = [
    ['navy blue', 'maroon', 'forest green', 'goldenrod', 'crimson', 'indigo', 'teal', 'olive', 'coral', 'slate gray'],
    ['crimson', 'teal', 'goldenrod', 'forest green', 'navy blue', 'slate gray', 'indigo', 'maroon', 'coral', 'olive'],
    ['saffron', 'burgundy', 'mauve', 'mustard', 'emerald', 'rust', 'charcoal', 'periwinkle', 'sepia', 'turquoise'],
  ]
  for (const [index, targets] of expected.entries()) {
    const state = createColorRound({ level: 'hard', round: index + 1 })
    assert.equal(state.seconds, 10)
    assert.deepEqual(state.questions.map(({ target }) => target), targets)
  }
})

test('Hard Rounds 1 and 2 allow finishing after any number of mistakes', () => {
  for (const round of [1, 2]) {
    let state = createColorRound({ level: 'hard', round })
    for (const { target, options } of state.questions) {
      state = updateColorRound(state, { type: 'choose', name: options.find(({ name }) => name !== target).name })
      assert.equal(state.phase, 'feedback')
      state = updateColorRound(state, { type: 'next' })
    }
    assert.equal(state.phase, 'complete')
    assert.equal(state.mistakes, 10)
    assert.equal(state.score, 0)
  }
})

test('one mistake or timeout fails Hard Round 3 before progress can unlock', () => {
  const initial = createColorRound({ level: 'hard', round: 3 })
  const { target, options } = initial.questions[0]
  const wrong = updateColorRound(initial, { type: 'choose', name: options.find(({ name }) => name !== target).name })
  assert.equal(wrong.phase, 'failed')
  assert.equal(wrong.mistakes, 1)

  let timedOut = initial
  for (let second = 0; second < 10; second++) {
    timedOut = updateColorRound(timedOut, { type: 'tick', index: 0 })
  }
  assert.equal(timedOut.phase, 'failed')
  assert.equal(timedOut.mistakes, 1)
  assert.equal(updateColorRound(timedOut, { type: 'next' }), timedOut)
})

test('Extreme uses the original palette and ends on a wrong answer or five-second timeout', () => {
  const expected = [
    ['scarlet', 'vermilion', 'crimson', 'firebrick', 'russet', 'blood orange', 'brick', 'carmine', 'ruby', 'oxblood'],
    ['slate', 'ash gray', 'gunmetal', 'dark slate', 'lead', 'fog grey', 'steel', 'graphite', 'smoke', 'charcoal'],
    ['deep mauve', 'pale mauve', 'lavender grey', 'thistle', 'stone lilac', 'grey lilac', 'amethyst tint', 'dusty purple', 'ash lavender', 'smoke lilac'],
  ]
  for (const [index, targets] of expected.entries()) {
    const initial = createColorRound({ level: 'extreme', round: index + 1 })
    assert.equal(initial.seconds, 5)
    assert.deepEqual(initial.questions.map(({ target }) => target), targets)

    const { target, options } = initial.questions[0]
    const wrong = options.find(({ name }) => name !== target)
    assert.equal(updateColorRound(initial, { type: 'choose', name: wrong.name }).phase, 'failed')

    let timedOut = initial
    for (let second = 0; second < 5; second++) {
      timedOut = updateColorRound(timedOut, { type: 'tick', index: 0 })
    }
    assert.equal(timedOut.phase, 'failed')
    assert.equal(timedOut.seconds, 0)
  }
})
