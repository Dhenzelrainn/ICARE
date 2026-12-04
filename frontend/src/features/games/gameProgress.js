export const gameDifficulties = ['easy', 'medium', 'hard', 'extreme']
export const gameRounds = [1, 2, 3]

function asRecord(value) {
  return value && typeof value === 'object' && !Array.isArray(value) ? value : {}
}

export function readStoredValue(key) {
  try {
    return window.localStorage.getItem(key)
  } catch {
    return null
  }
}

export function readSavedRecord(key) {
  try {
    return asRecord(JSON.parse(readStoredValue(key)))
  } catch {
    return {}
  }
}

export function readRoundProgress(key) {
  const progress = readSavedRecord(key)
  for (const difficulty of gameDifficulties) {
    const level = { ...asRecord(progress[difficulty]) }
    for (const number of gameRounds) {
      const round = `r${number}`
      level[round] = level[round] === true
    }
    progress[difficulty] = level
  }
  return progress
}

export function saveGameProgress(key, progress) {
  try {
    window.localStorage.setItem(key, JSON.stringify(progress))
  } catch {
    // A blocked storage backend must not prevent play.
  }
}

function writeStoredValue(key, value) {
  try {
    window.localStorage.setItem(key, value)
  } catch {
    // A blocked storage backend must not prevent play.
  }
}

const roundKeys = { animals: 'animalProgress', fruitsveg: 'fruitProgress', daysmonths: 'daysProgress' }

// Writes whatever the menus of that game read to unlock the next choice.
export function saveRoundWin(game, level, round) {
  if (game === 'bodyparts') {
    writeStoredValue(`${level}body_r${round}_done`, 'true')
    const nextLevel = gameDifficulties[gameDifficulties.indexOf(level) + 1]
    // This record holds one flag per difficulty, not per round.
    if (round === 3 && nextLevel) saveGameProgress('bodypartsProgress', { ...readSavedRecord('bodypartsProgress'), [nextLevel]: true })
    return
  }
  completeGameRound(roundKeys[game], level, round)
  if (game === 'daysmonths') writeStoredValue(`${level}days_r${round}_done`, 'true')
}

export function completeGameRound(key, level, round) {
  const progress = readRoundProgress(key)
  progress[level][`r${round}`] = true
  saveGameProgress(key, progress)
}
