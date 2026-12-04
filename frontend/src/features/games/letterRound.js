import { shuffled } from './gameChoices.js'
import { letterWords } from './letterWords.js'

const vowels = ['A', 'E', 'I', 'O', 'U']
const alphabet = [...'ABCDEFGHIJKLMNOPQRSTUVWXYZ']

function rulesFor(level, round) {
  if (level === 'easy') {
    return {
      secondsPerItem: 12,
      mistakeLimit: 3,
      mode: ['type', 'vowels', 'choices'][round - 1],
      blank: ['first', 'vowel', 'inner'][round - 1],
      advanceAfter: round === 1 ? 900 : 700,
    }
  }
  const vowelOnly = level === 'medium' && round > 1
  return {
    secondsPerItem: { medium: vowelOnly ? 10 : 12, hard: 8, extreme: 5 }[level],
    mistakeLimit: vowelOnly ? 2 : 3,
    mode: 'type',
    blank: vowelOnly ? 'vowel' : 'any',
    vowelOnly,
    advanceAfter: 0,
  }
}

function blankPosition(word, blank) {
  if (blank === 'first') return 0
  if (blank === 'vowel') return word.search(/[AEIOU]/)
  if (blank === 'inner') return 1 + Math.floor(Math.random() * (word.length - 1))
  return Math.floor(Math.random() * word.length)
}

function makeItem([word, picture = ''], { blank, mode }) {
  const position = blankPosition(word, blank)
  const answer = word[position]
  let choices = []
  if (mode === 'vowels') choices = vowels
  if (mode === 'choices') {
    choices = shuffled([answer, ...shuffled(alphabet.filter(letter => letter !== answer)).slice(0, 4)])
  }
  return { word, picture, answer, choices, display: `${word.slice(0, position)}_${word.slice(position + 1)}` }
}

export function createLetterRound({ level, round }) {
  const rules = rulesFor(level, round)
  return {
    ...rules,
    level,
    round,
    seconds: rules.secondsPerItem,
    items: letterWords[level][round - 1].map(row => makeItem(row, rules)),
    index: 0,
    score: 0,
    mistakes: 0,
    feedback: '',
    correct: false,
    phase: 'question',
  }
}

function failureMessage({ level, round }, timedOut) {
  if (level === 'easy') return round === 1 ? '😢 Talo! Subukan ulit!' : 'Talo! Subukan ulit.'
  if (level === 'medium') return round === 1 ? 'Hindi nakumpleto ang round.' : 'Hindi mo natapos ang round. Subukan muli.'
  return timedOut ? 'Naubos na ang oras.' : 'Tatlong beses ka nang nagkamali.'
}

function wrongMessage({ level }) {
  return level === 'easy' || level === 'medium' ? 'Mali!' : 'Mali, subukan muli.'
}

export function updateLetterRound(state, action) {
  if (state.phase === 'feedback' && action.type === 'next') {
    if (state.index + 1 === state.items.length) return { ...state, phase: 'complete' }
    return { ...state, index: state.index + 1, seconds: state.secondsPerItem, phase: 'question', feedback: '', correct: false }
  }
  if (state.phase !== 'question' || state.index !== action.index) return state

  if (action.type === 'tick') {
    const seconds = state.seconds - 1
    if (seconds === 0) return { ...state, seconds, phase: 'failed', feedback: failureMessage(state, true) }
    return { ...state, seconds }
  }

  if (action.type !== 'choose') return state
  const letter = action.letter.toUpperCase()
  if (state.vowelOnly && !vowels.includes(letter)) return { ...state, feedback: 'Vowel lang!' }
  if (letter === state.items[state.index].answer) {
    const feedback = state.level === 'easy' && state.round === 1 ? '🎉 Tama! Galing!' : 'Tama!'
    return { ...state, score: state.score + 1, phase: 'feedback', feedback, correct: true }
  }
  const mistakes = state.mistakes + 1
  if (mistakes === state.mistakeLimit) {
    return { ...state, mistakes, phase: 'failed', feedback: failureMessage(state, false) }
  }
  return { ...state, mistakes, feedback: wrongMessage(state) }
}
