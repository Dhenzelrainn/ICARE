import { shuffled } from './gameChoices.js'
import { shapePalettes } from './shapePalettes.js'

export const shapeItemCount = 10
const rules = {
  easy: { seconds: 15, maxMistakes: 3 },
  medium: { seconds: 12, maxMistakes: 2 },
  hard: { seconds: 6, maxMistakes: 2 },
  extreme: { seconds: 4, maxMistakes: 1 },
}

export function makeShapeQuestion({ level, round }, index) {
  const palette = shapePalettes[level][round]
  const target = level === 'easy' ? palette[index] : palette[Math.floor(Math.random() * palette.length)]
  const count = { easy: 4, medium: 9, hard: 9, extreme: 12 }[level]
  const alternatives = shuffled(palette.filter(shape => shape !== target)).slice(0, count - 1)
  return { target, options: shuffled([target, ...alternatives]) }
}

export function createShapeRound(config) {
  const { level, round } = config
  return {
    ...rules[level],
    level,
    round,
    index: 0,
    score: 0,
    mistakes: 0,
    phase: 'question',
    feedback: '',
    correct: false,
    question: makeShapeQuestion(config, 0),
  }
}

function advance(state, question) {
  return {
    ...state,
    index: state.index + 1,
    seconds: rules[state.level].seconds,
    phase: 'question',
    feedback: '',
    correct: false,
    question,
  }
}

function miss(state, timeout) {
  if (state.level === 'extreme') {
    return { ...state, phase: 'complete', mistakes: timeout ? state.mistakes : state.mistakes + 1 }
  }
  const mistakes = state.mistakes + 1
  const retryCurrent = state.level === 'easy' && !timeout
  let feedback = state.level === 'easy' && state.round === 1 ? 'Mali, subukan ulit!' : 'Mali!'
  if (timeout) feedback = state.level === 'easy' ? 'Naubos ang oras!' : 'Ubos na ang oras!'
  return {
    ...state,
    mistakes,
    correct: false,
    feedback,
    phase: mistakes >= state.maxMistakes ? 'failed' : (retryCurrent ? 'question' : 'feedback'),
  }
}

export function updateShapeRound(state, action) {
  if (action.type === 'next' && state.phase === 'feedback') {
    if (state.index + 1 === shapeItemCount) return { ...state, phase: 'complete' }
    return advance(state, action.question)
  }
  if (state.phase !== 'question' || action.index !== state.index) return state

  if (action.type === 'tick') {
    const remaining = { ...state, seconds: state.seconds - 1 }
    return remaining.seconds === 0 ? miss(remaining, true) : remaining
  }

  if (action.type === 'choose') {
    if (action.name !== state.question.target[0]) return miss(state, false)

    const scored = { ...state, score: state.score + 1 }
    if (state.level === 'extreme') return advance(scored, action.question)
    let feedback = 'Tama!'
    if (state.level === 'easy' && state.round === 1) feedback = 'Tama! Ang galing!'
    if (state.level === 'medium' && state.round === 3) feedback = 'Tama! Magaling!'
    if (state.level === 'hard' && state.round === 1) feedback = 'Tama! Ang husay!'
    return { ...scored, phase: 'feedback', feedback, correct: true }
  }
  return state
}
