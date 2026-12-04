import { animalItems, animalPools } from './animalQuestions.js'
import { shuffled } from './gameChoices.js'
import { lessonDone, lessonPools, lessonRows } from './lessonQuestions.js'
import { lessonPrompt, lessonRules } from './lessonRules.js'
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

const animalRules = {
  easy: { seconds: 20, mistakeLimit: 3 },
  medium: { seconds: 15, mistakeLimit: 3 },
  hard: { seconds: 30, mistakeLimit: 2 },
  extreme: { seconds: 10, mistakeLimit: 1 },
}

function makeAnimalQuestions(level, round) {
  const pool = animalPools[level][round - 1]
  return animalItems[level][round - 1].map(([display, answer, ...fixed]) => {
    const wrong = fixed.length ? fixed : shuffled(pool.filter(name => name !== answer)).slice(0, 3)
    return { prompt: 'Anong hayop ito?', spoken: 'Anong hayop ito?', display, answer, options: shuffled([answer, ...wrong]) }
  })
}

function animalSpeech(level, round) {
  let wrong = 'Mali, subukan muli.'
  if (level === 'hard' || (level === 'medium' && round > 1)) wrong = 'Mali.'
  if (level === 'extreme') wrong = 'Mali!'
  const extremeDone = ['Great job! Extreme Round 1 complete!', 'Extreme — Round 2 complete!', 'Great job! Extreme — Round 3 complete!']
  return { wrong, done: { hard: 'Panalo ka! 🎉', extreme: extremeDone[round - 1] }[level] ?? '' }
}

function makeLessonQuestions(game, level, round) {
  const rows = lessonRows[game][level][round - 1]
  const pool = lessonPools[game][level][round - 1]
  const names = pool.length ? pool : [...new Set(rows.map(row => row[1]))]
  return rows.map(([shown, answer, ...fixed]) => {
    const wrong = fixed.length ? fixed : shuffled(names.filter(name => name !== answer)).slice(0, 3)
    const prompt = game === 'daysmonths' ? shown : lessonPrompt(game, level, round)
    // Easy Fruits reads the fruit aloud so the child can match it to a name.
    const spoken = game === 'fruitsveg' && level === 'easy' ? `Alin dito ang ${answer}?` : prompt
    return { prompt, spoken, display: game === 'daysmonths' ? '' : shown, answer, options: shuffled([answer, ...wrong]) }
  })
}

// How a game spends a mistake. Opposites, Numbers and Weather keep their own handling below.
function missRules(game, level, round) {
  if (game === 'animals') {
    const { seconds, mistakeLimit } = animalRules[level]
    return { seconds, allowed: mistakeLimit, failAt: mistakeLimit, retry: false, timeout: "Time's up!", failed: 'Talo ka.', ...animalSpeech(level, round) }
  }
  const rules = lessonRules[game]?.[level]
  if (!rules) return null
  const silent = game === 'fruitsveg' && level === 'easy'
  return { ...rules, wrong: silent ? '' : null, done: lessonDone[game][level][round - 1] }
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
  } else if (game === 'animals') {
    questions = makeAnimalQuestions(level, round)
  } else if (game === 'weather') {
    questions = makeWeatherQuestions(level, round)
  } else {
    questions = makeLessonQuestions(game, level, round)
  }
  const rules = missRules(game, level, round)
  const seconds = rules ? rules.seconds : secondsByLevel[level]

  return {
    game,
    secondsPerItem: seconds,
    seconds,
    mistakeLimit: rules ? rules.allowed : quizMistakeLimit,
    rules,
    // Rounds with rules keep their order. Numbers draws ten distinct amounts from the whole level range.
    questions: rules ? questions : shuffled(questions).slice(0, 10),
    praise: game === 'opposites' ? oppositePraise[level][round - 1]
      : game === 'numbers' ? numberSpeech[level][round - 1][1]
        : 'Tama!',
    index: 0,
    score: 0,
    mistakes: 0,
    feedback: '',
    correct: false,
    phase: 'question',
  }
}

function spendMistake(state, feedback) {
  const mistakes = state.mistakes + 1
  if (mistakes >= state.rules.failAt) return { ...state, mistakes, phase: 'failed', feedback: state.rules.failed }
  return { ...state, mistakes, phase: 'feedback', feedback }
}

export function updateQuizRound(state, action) {
  if (state.phase === 'feedback' && action.type === 'next') {
    const repeats = state.rules?.retry && !state.correct
    if (!repeats && state.index + 1 === state.questions.length) return { ...state, phase: 'complete' }
    return {
      ...state,
      index: repeats ? state.index : state.index + 1,
      seconds: state.secondsPerItem,
      phase: 'question',
      feedback: '',
      correct: false,
    }
  }
  if (state.phase !== 'question' || state.index !== action.index) return state

  if (action.type === 'tick') {
    if (state.seconds === null) return state
    const seconds = state.seconds - 1
    if (seconds === 0 && state.rules) return spendMistake({ ...state, seconds }, state.rules.timeout)
    if (seconds === 0) return { ...state, seconds, phase: 'failed', feedback: 'Naubos na ang oras.' }
    return { ...state, seconds }
  }

  if (action.type !== 'choose') return state
  if (action.option === state.questions[state.index].answer) {
    return { ...state, score: state.score + 1, phase: 'feedback', feedback: 'Tama!', correct: true }
  }

  if (state.rules) return spendMistake(state, 'Mali!')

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
