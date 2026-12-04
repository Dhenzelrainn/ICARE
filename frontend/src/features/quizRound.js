import { shuffled } from './gameChoices.js'
import { oppositeQuestions } from './oppositeQuestions.js'
import { weatherIcons, weatherNames, weatherStories } from './weatherQuestions.js'

const secondsByLevel = { easy: 12, medium: 10, hard: 8, extreme: 5 }
export const quizMistakeLimit = 3
const numberMaximums = { easy: 10, medium: 20, hard: 30, extreme: 40 }
const countedThings = [['🔵', 'bilog'], ['⭐', 'bituin'], ['🍎', 'mansanas']]
const numberSpeech = {
  easy: [0, 1, 2].map(round => [`Ilang ${countedThings[round][1]} ang nakikita mo? Piliin ang tamang bilang.`, 'Tama! Magaling.']),
  medium: [
    ['Bilangin ang mga bilog at piliin ang tamang bilang.', 'Tama! Magaling.'],
    ['Bilangin ang mga bituin at piliin ang tamang bilang.', 'Tama! Magaling.'],
    ['Bilangin ang mga mansanas at piliin ang tamang bilang.', 'Tama! Magaling.'],
  ],
  hard: [
    ['Bilangin ang mga bilog at piliin ang tamang bilang. Mas mabilis ngayon!', 'Tama! Ang galing.'],
    ['Bilangin ang mga bituin at piliin ang tamang bilang. Mas mabilis pa rin!', 'Tama! Astig.'],
    ['Bilangin ang mga mansanas at piliin ang tamang bilang. Ito na ang huling hard round!', 'Tama! Panalo.'],
  ],
  extreme: [
    ['Bilangin nang mabilis ang mga bilog at piliin ang tamang bilang.', 'Tama! Ang bilis mo.'],
    ['Bilangin ang mga bituin nang sobrang bilis at piliin ang tamang bilang.', 'Tama! Grabe ang galing.'],
    ['Ito na ang pinaka-mabilis! Bilangin ang mga mansanas at piliin ang tamang bilang.', 'Tama! Champion ka.'],
  ],
}
const oppositePraise = {
  easy: ['Tama! Magaling.', 'Tama! Tuloy lang.', 'Tama! Panalo.'],
  medium: ['Tama! Galing.', 'Tama! Galing.', 'Tama! Ayos yan.'],
  hard: ['Tama! Astig.', 'Tama! Ang bilis mo.', 'Tama! Galing mo.'],
  extreme: ['Tama! Ang bilis mo.', 'Tama! Grabe, ang bilis mo.', 'Tama! Solid.'],
}
const oppositeIntros = { medium: 'Medium na tayo. ', hard: 'Hard na ito. ', extreme: 'Extreme na ito. ' }

function spokenOpposite(level, round, word) {
  if (level === 'extreme' && round === 3) return `Alin ang kabaligtaran ng pariralang: ${word}?`
  const intro = round === 1 ? oppositeIntros[level] ?? '' : ''
  return `${intro}Alin ang kabaligtaran ng salitang ${word}?`
}

function makeNumberQuestions(level, round) {
  const [emoji, noun] = countedThings[round - 1]
  const amounts = Array.from({ length: numberMaximums[level] }, (_, index) => index + 1)
  return amounts.map(count => ({
    prompt: `Ilang ${noun} ang nakikita mo?`,
    spoken: numberSpeech[level][round - 1][0],
    display: emoji.repeat(count),
    answer: count,
    options: shuffled([count, ...shuffled(amounts.filter(amount => amount !== count)).slice(0, 3)]),
  }))
}

function makeWeatherQuestion(prompt, answer, pool, display = '') {
  const alternatives = shuffled(pool.filter(choice => choice !== answer)).slice(0, 3)
  return { prompt, display, answer, options: shuffled([answer, ...alternatives]) }
}

function makeWeatherQuestions(level, round) {
  if (level === 'medium') {
    return weatherStories[round - 1].map(([sentence, answer]) =>
      makeWeatherQuestion('Alin dito yung tamang weather?', answer, weatherIcons, sentence),
    )
  }

  const names = weatherNames[level][round - 1]
  if (level === 'easy') {
    return names.map((name, index) =>
      makeWeatherQuestion(`Alin dito yung ${name.toLowerCase()}?`, weatherIcons[index], weatherIcons),
    )
  }

  const prompt = level === 'hard'
    ? 'Ano ang tawag sa weather na ito?'
    : 'Ano ang tamang weather para sa larawang ito?'
  return names.map((name, index) => makeWeatherQuestion(prompt, name, names, weatherIcons[index]))
}

export function createQuizRound({ game, level, round }) {
  let questions
  if (game === 'opposites') {
    questions = oppositeQuestions[level][round - 1].map(([word, answer, ...distractors]) => ({
      prompt: 'Piliin ang kabaligtaran ng salitang nasa loob ng kahon.',
      display: word,
      spoken: spokenOpposite(level, round, word),
      answer,
      options: shuffled([answer, ...distractors]),
    }))
  } else if (game === 'numbers') {
    questions = makeNumberQuestions(level, round)
  } else {
    questions = makeWeatherQuestions(level, round)
  }

  return {
    game,
    secondsPerItem: secondsByLevel[level],
    seconds: secondsByLevel[level],
    // Numbers draws ten distinct amounts from the whole level range.
    questions: shuffled(questions).slice(0, 10),
    praise: {
      opposites: oppositePraise[level][round - 1],
      numbers: numberSpeech[level][round - 1][1],
      weather: 'Tama!',
    }[game],
    index: 0,
    score: 0,
    mistakes: 0,
    feedback: '',
    correct: false,
    phase: 'question',
  }
}

export function updateQuizRound(state, action) {
  if (state.phase === 'feedback' && action.type === 'next') {
    if (state.index + 1 === state.questions.length) return { ...state, phase: 'complete' }
    return {
      ...state,
      index: state.index + 1,
      seconds: state.secondsPerItem,
      phase: 'question',
      feedback: '',
      correct: false,
    }
  }
  if (state.phase !== 'question' || state.index !== action.index) return state

  if (action.type === 'tick') {
    const seconds = state.seconds - 1
    if (seconds === 0) return { ...state, seconds, phase: 'failed', feedback: 'Naubos na ang oras.' }
    return { ...state, seconds }
  }

  if (action.type !== 'choose') return state
  if (action.option === state.questions[state.index].answer) {
    return { ...state, score: state.score + 1, phase: 'feedback', feedback: 'Tama!', correct: true }
  }

  const mistakes = state.mistakes + 1
  if (mistakes === quizMistakeLimit) {
    const feedback = state.game === 'numbers' ? 'Tatlong beses ka nang nagkamali.' : 'Tatlong beses kang nagkamali.'
    return { ...state, mistakes, phase: 'failed', feedback }
  }
  const retries = state.game !== 'weather'
  return {
    ...state,
    mistakes,
    phase: retries ? 'question' : 'feedback',
    feedback: retries ? 'Mali, subukan muli.' : 'Mali! Subukan ulit.',
  }
}
