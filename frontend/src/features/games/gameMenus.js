import { getColorMenu } from './colorMenus.js'
import { gameDifficulties, gameRounds, readRoundProgress, readSavedRecord, readStoredValue, saveGameProgress } from './gameProgress.js'

const finishRound = 'Finish a round to unlock the next.'
const finishDifficulty = 'Finish a difficulty to unlock the next.'
const chooseRound = 'Select a Round'
const levelLabels = ['Easy', 'Medium', 'Hard', 'Extreme']

const categories = {
  animals: {
    label: 'Animals', key: 'animalProgress', gateFirstRound: true,
    notes: [finishRound, 'Complete Medium rounds to unlock Hard Mode.', 'Hard Mode: 30 seconds · 2 mistakes allowed · 10 items', '10 seconds · 1 mistake allowed · Hard animal sets'],
  },
  bodyparts: {
    label: 'Body Parts', stem: 'body', key: 'bodypartsProgress', difficultyFlags: true,
    heading: 'BODY PARTS GAME', flatRounds: true,
    note: 'Complete Easy → unlock Medium → unlock Hard → unlock Extreme',
    extraNote: 'Progress is saved locally in your browser. Clear site data to reset.',
    subtitles: ['Choose a Round', chooseRound, chooseRound, chooseRound],
  },
  daysmonths: {
    label: 'Days & Months', stem: 'days', key: 'daysProgress', flatRounds: true,
    heading: 'Days & Months', gateFirstRound: true,
    subtitles: ['Piliin ang Round', chooseRound, 'Choose a Round', chooseRound],
    notes: [null, null, null, '10 seconds • 1 mistake only • Super difficult logic questions'],
  },
  fruitsveg: {
    label: 'Fruits & Vegetables', stem: 'fruits', key: 'fruitProgress', gateFirstRound: true,
    subtitles: ['Piliin ang round. Kumpletuhin para ma-unlock ang susunod.', 'Bawat round ay may 10 items (halo prutas at gulay).', 'Bawat round mas mahirap at mas mabilis ang timer.'],
    notes: ['3 rounds • 10 items bawat isa', 'Tapusin ang round para ma-unlock ang susunod.', 'Tapusin ang round para ma-unlock ang kasunod.', '10s • 1 mistake only • Hardest fruits & vegetables'],
  },
  letters: {
    label: 'Letters', key: 'lettersProgress', cleanUrls: true,
    notes: [finishRound, finishRound, 'Complete each round to unlock the next.', 'Tapusin ang bawat round para ma-unlock ang kasunod.'],
  },
  numbers: {
    label: 'Numbers', key: 'numbersProgress', note: finishDifficulty, includeCategory: true,
    roundNote: 'Tapusin ang round para ma-unlock ang kasunod.',
  },
  opposites: { label: 'Opposites', stem: 'opp', key: 'oppProgress', includeCategory: true, roundNote: finishRound },
  shapes: {
    label: 'Shapes', key: 'shapesProgress', cleanUrls: true, gateFirstRound: true, note: finishDifficulty,
    includeCategory: true,
    subtitles: [null, chooseRound],
    notes: [finishRound, 'Complete each round to unlock the next.', 'Hard rules: 6 seconds per item · 2 mistakes allowed · Advanced shapes.', finishRound],
  },
  weather: { label: 'Weather', key: 'weatherProgress', note: finishDifficulty, includeCategory: true, roundNote: finishRound },
}

const menus = new Map()
for (const [category, game] of Object.entries(categories)) {
  const base = `/${category}`
  const extension = game.cleanUrls ? '' : '.html'
  const stem = game.stem ?? category
  const difficultyChoices = gameDifficulties.map((level, index) => ({
    label: game.difficultyFlags ? level.toUpperCase() : levelLabels[index],
    href: `${base}/${level}${stem}${extension}`,
    prerequisite: index === 0 ? null : [gameDifficulties[index - 1], 'r3'],
    difficultyFlag: game.difficultyFlags && index > 0 ? level : null,
  }))
  menus.set(base, {
    heading: game.heading ?? `${game.label}: Choose Difficulty`,
    back: game.difficultyFlags ? null : '/Dashboard',
    note: game.note,
    extraNote: game.extraNote,
    storageKey: game.key,
    difficultyFlags: game.difficultyFlags,
    choices: difficultyChoices,
  })

  gameDifficulties.forEach((level, index) => {
    const levelLabel = levelLabels[index]
    const roundBase = `${base}/${level}${stem}`
    const usesFlatProgress = game.flatRounds && (category === 'bodyparts' || level !== 'extreme')
    const repairSequence = category === 'weather' || (category === 'shapes' && ['medium', 'hard'].includes(level))
    const requirePrevious = index > 0 && game.gateFirstRound && !usesFlatProgress
    const choices = gameRounds.map((number) => ({
      label: `Round ${number}`,
      href: `${roundBase}_r${number}${extension}`,
      prerequisite: number > 1 ? [level, `r${number - 1}`] : (requirePrevious ? [gameDifficulties[index - 1], 'r3'] : null),
      flatKey: usesFlatProgress && number > 1 ? `${level}${stem}_r${number - 1}_done`
        : (category === 'bodyparts' && level === 'extreme' && number === 1 ? 'hardbody_r3_done' : null),
    }))
    menus.set(`${roundBase}${extension}`, {
      heading: usesFlatProgress || category === 'daysmonths' || (category === 'fruitsveg' && level === 'easy')
        ? `${levelLabel}: ${game.label}`
        : `${levelLabel}${game.includeCategory ? ` ${game.label}` : ''}: Choose Round`,
      subtitle: game.subtitles?.[index],
      note: game.notes?.[index] ?? game.roundNote,
      back: base,
      storageKey: game.key,
      flat: usesFlatProgress,
      strictFlat: category === 'bodyparts' && level === 'easy',
      repairSequence: repairSequence ? level : null,
      requireMedium: category === 'shapes' && level === 'hard',
      extreme: category === 'animals' && level === 'extreme',
      choices,
    })
  })
}

export function getGameMenu(pathname) {
  return getColorMenu(pathname) ?? menus.get(pathname)
}

export function readMenuChoices(menu, repair = false) {
  const { storageKey, flat, strictFlat, difficultyFlags, repairSequence, requireMedium } = menu
  let progress
  if (difficultyFlags) {
    progress = readSavedRecord(storageKey)
  } else if (!flat) {
    progress = readRoundProgress(storageKey)
    if (repairSequence) {
      const level = progress[repairSequence]
      if (requireMedium && !progress.medium.r3) level.r1 = false
      if (!level.r1) level.r2 = false
      if (!level.r2) level.r3 = false
    }
    if (repair) saveGameProgress(storageKey, progress)
  }

  return menu.choices.map(({ label, href, prerequisite, flatKey, difficultyFlag }) => {
    let unlocked = true
    if (difficultyFlag) {
      unlocked = Boolean(progress[difficultyFlag])
    } else if (flatKey) {
      const value = readStoredValue(flatKey)
      unlocked = strictFlat ? value === 'true' : Boolean(value)
    } else if (prerequisite) {
      unlocked = progress[prerequisite[0]][prerequisite[1]]
    }
    return { label, href, locked: !unlocked }
  })
}
