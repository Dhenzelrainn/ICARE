import { shuffled } from './gameChoices.js'

const easyPalettes = {
  1: [
    { name: 'red', hex: '#ff4b4b' },
    { name: 'blue', hex: '#4ba3ff' },
    { name: 'green', hex: '#4bff4b' },
    { name: 'yellow', hex: '#ffe344' },
    { name: 'orange', hex: '#ffa53b' },
    { name: 'purple', hex: '#b56bff' },
    { name: 'pink', hex: '#ff66a3' },
    { name: 'brown', hex: '#8b5a2b' },
    { name: 'black', hex: '#000000' },
    { name: 'white', hex: '#ffffff' },
  ],
  2: [
    { name: 'maroon', hex: '#800000' },
    { name: 'navy', hex: '#001f54' },
    { name: 'lime', hex: '#bfff00' },
    { name: 'cyan', hex: '#00e5ff' },
    { name: 'violet', hex: '#9400d3' },
    { name: 'beige', hex: '#f5e4c3' },
    { name: 'teal', hex: '#008080' },
    { name: 'magenta', hex: '#ff00c8' },
    { name: 'gray', hex: '#808080' },
    { name: 'gold', hex: '#ffd700' },
  ],
  3: [
    { name: 'teal', hex: '#008080' },
    { name: 'olive', hex: '#808000' },
    { name: 'coral', hex: '#ff7f50' },
    { name: 'indigo', hex: '#4b0082' },
    { name: 'mint', hex: '#98ff98' },
    { name: 'rust', hex: '#b7410e' },
    { name: 'silver', hex: '#c0c0c0' },
    { name: 'olivegreen', hex: '#6b8e23' },
    { name: 'peach', hex: '#ffe5b4' },
    { name: 'plum', hex: '#8e4585' },
  ],
}

const rulesByLevel = {
  easy: {
    palettes: easyPalettes,
    seconds: 20,
    maxMistakes: 3,
    timeoutFeedback: "Time's up!",
    failurePhase: 'complete',
  },
  medium: {
    palettes: {
      1: [
        { name: 'crimson', hex: '#dc143c' },
        { name: 'royal blue', hex: '#4169e1' },
        { name: 'forest green', hex: '#228b22' },
        { name: 'sunflower', hex: '#ffc512' },
        { name: 'aqua', hex: '#00ffff' },
        { name: 'plum', hex: '#dda0dd' },
        { name: 'tan', hex: '#d2b48c' },
        { name: 'charcoal', hex: '#333333' },
        { name: 'sky blue', hex: '#87ceeb' },
        { name: 'salmon', hex: '#fa8072' },
      ],
      2: [
        { name: 'burgundy', hex: '#800020' },
        { name: 'indigo', hex: '#4b0082' },
        { name: 'mint', hex: '#98ffb3' },
        { name: 'amber', hex: '#ffbf00' },
        { name: 'turquoise', hex: '#40e0d0' },
        { name: 'lavender', hex: '#e6e6fa' },
        { name: 'sand', hex: '#c2b280' },
        { name: 'slate', hex: '#708090' },
        { name: 'peach', hex: '#ffdab9' },
        { name: 'olive', hex: '#556b2f' },
      ],
      3: easyPalettes[3],
    },
    seconds: 15,
    maxMistakes: 3,
    timeoutFeedback: 'Ubos na ang oras!',
    failurePhase: 'failed',
  },
  hard: {
    palettes: {
      1: [
        { name: 'navy blue', hex: '#001f54' },
        { name: 'maroon', hex: '#800000' },
        { name: 'forest green', hex: '#0b6623' },
        { name: 'goldenrod', hex: '#daa520' },
        { name: 'crimson', hex: '#dc143c' },
        { name: 'indigo', hex: '#4b0082' },
        { name: 'teal', hex: '#008080' },
        { name: 'olive', hex: '#556b2f' },
        { name: 'coral', hex: '#ff7f50' },
        { name: 'slate gray', hex: '#708090' },
      ],
      2: [
        { name: 'crimson', hex: '#dc143c' },
        { name: 'teal', hex: '#008080' },
        { name: 'goldenrod', hex: '#daa520' },
        { name: 'forest green', hex: '#0b6623' },
        { name: 'navy blue', hex: '#001f54' },
        { name: 'slate gray', hex: '#708090' },
        { name: 'indigo', hex: '#4b0082' },
        { name: 'maroon', hex: '#800000' },
        { name: 'coral', hex: '#ff7f50' },
        { name: 'olive', hex: '#556b2f' },
      ],
      3: [
        { name: 'saffron', hex: '#f4c430' },
        { name: 'burgundy', hex: '#800020' },
        { name: 'mauve', hex: '#e0b0ff' },
        { name: 'mustard', hex: '#ffdb58' },
        { name: 'emerald', hex: '#50c878' },
        { name: 'rust', hex: '#b7410e' },
        { name: 'charcoal', hex: '#333333' },
        { name: 'periwinkle', hex: '#ccccff' },
        { name: 'sepia', hex: '#704214' },
        { name: 'turquoise', hex: '#40e0d0' },
      ],
    },
    seconds: 10,
    maxMistakes: null,
    timeoutFeedback: '⏳ Ubos na ang oras!',
    wrongFeedback: '❌ Mali!',
    failurePhase: 'failed',
    roundOverrides: {
      1: { timeoutFeedback: "⏳ Time's up!", wrongFeedback: 'Mali!' },
      3: { maxMistakes: 1 },
    },
  },
  extreme: {
    palettes: {
      1: [
        { name: 'scarlet', hex: '#ff2400' },
        { name: 'vermilion', hex: '#e34234' },
        { name: 'crimson', hex: '#dc143c' },
        { name: 'firebrick', hex: '#b22222' },
        { name: 'russet', hex: '#80461b' },
        { name: 'blood orange', hex: '#ff3f00' },
        { name: 'brick', hex: '#9c2b0f' },
        { name: 'carmine', hex: '#960018' },
        { name: 'ruby', hex: '#9b111e' },
        { name: 'oxblood', hex: '#4a0000' },
      ],
      2: [
        { name: 'slate', hex: '#626a7c' },
        { name: 'ash gray', hex: '#b2beb5' },
        { name: 'gunmetal', hex: '#2c3539' },
        { name: 'dark slate', hex: '#2f4f4f' },
        { name: 'lead', hex: '#3a3f44' },
        { name: 'fog grey', hex: '#ced4da' },
        { name: 'steel', hex: '#7a8b8c' },
        { name: 'graphite', hex: '#474a51' },
        { name: 'smoke', hex: '#738276' },
        { name: 'charcoal', hex: '#36454f' },
      ],
      3: [
        { name: 'deep mauve', hex: '#98739a' },
        { name: 'pale mauve', hex: '#c9aecf' },
        { name: 'lavender grey', hex: '#c4c3d0' },
        { name: 'thistle', hex: '#d8bfd8' },
        { name: 'stone lilac', hex: '#b9a0b2' },
        { name: 'grey lilac', hex: '#d4cadb' },
        { name: 'amethyst tint', hex: '#b39eb5' },
        { name: 'dusty purple', hex: '#a398a9' },
        { name: 'ash lavender', hex: '#c7c1cc' },
        { name: 'smoke lilac', hex: '#a89bae' },
      ],
    },
    seconds: 5,
    maxMistakes: 1,
    timeoutFeedback: 'Ubos na ang oras!',
    failurePhase: 'failed',
    roundOverrides: {
      2: { timeoutFeedback: '⏳ Ubos ang oras!', wrongFeedback: '❌ Mali!' },
      3: { timeoutFeedback: 'Ubos na oras!' },
    },
  },
}

export function createColorRound({ level = 'easy', round = 1 } = {}) {
  const { palettes, roundOverrides, ...defaults } = rulesByLevel[level]
  const rules = { ...defaults, ...roundOverrides?.[round] }
  const palette = palettes[round]
  return {
    rules,
    questions: palette.map((target) => {
      const alternatives = shuffled(palette.filter((color) => color !== target)).slice(0, 3)
      return { target: target.name, options: shuffled([target, ...alternatives]) }
    }),
    index: 0,
    seconds: rules.seconds,
    score: 0,
    mistakes: 0,
    phase: 'question',
    feedback: '',
  }
}

function wrongAnswer(state, feedback) {
  const mistakes = state.mistakes + 1
  const { maxMistakes, failurePhase } = state.rules
  return {
    ...state,
    mistakes,
    feedback,
    phase: maxMistakes !== null && mistakes >= maxMistakes ? failurePhase : 'feedback',
  }
}

export function updateColorRound(state, action) {
  if (state.phase === 'feedback' && action.type === 'next') {
    if (state.index + 1 === state.questions.length) return { ...state, phase: 'complete' }
    return {
      ...state,
      index: state.index + 1,
      seconds: state.rules.seconds,
      phase: 'question',
      feedback: '',
    }
  }

  if (state.phase !== 'question') return state

  if (action.type === 'tick' && action.index === state.index) {
    const remaining = { ...state, seconds: state.seconds - 1 }
    return remaining.seconds === 0 ? wrongAnswer(remaining, state.rules.timeoutFeedback) : remaining
  }

  if (action.type === 'choose') {
    if (action.name !== state.questions[state.index].target) {
      return wrongAnswer(state, state.rules.wrongFeedback ?? 'Mali!')
    }
    return { ...state, score: state.score + 1, phase: 'feedback', feedback: 'Tama!' }
  }

  return state
}
