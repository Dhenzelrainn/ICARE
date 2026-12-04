import { completeGameRound, gameRounds } from './gameProgress.js'

const levels = [
  { id: 'easy', label: 'Easy', note: 'Finish a round to unlock the next.' },
  { id: 'medium', label: 'Medium', note: 'Complete Medium rounds to unlock Hard Mode.' },
  { id: 'hard', label: 'Hard', note: 'Hard mode: 10s per item · 1 mistake only · +1 per correct' },
  { id: 'extreme', label: 'Extreme', note: '5 seconds · 0 mistakes allowed · Super difficult colors' },
]
const storageKey = 'colorProgress'
const menuPath = (level) => `/colors/${level.id}colors`

export function getColorMenu(pathname) {
  if (pathname === '/colors') {
    return {
      heading: 'Colors: Choose Difficulty',
      storageKey,
      back: '/Dashboard',
      choices: levels.map((level, index) => ({
        label: level.label,
        href: menuPath(level),
        prerequisite: index === 0 ? null : [levels[index - 1].id, 'r3'],
      })),
    }
  }

  const index = levels.findIndex((level) => pathname === menuPath(level))
  if (index < 0) return null

  const { id, label, note } = levels[index]
  return {
    heading: `${label}: Choose Round`,
    storageKey,
    back: '/colors',
    note,
    extreme: id === 'extreme',
    choices: gameRounds.map((number) => ({
      label: `Round ${number}`,
      href: id === 'easy' ? `/colors/easy/${number}` : `/colors/${id}_round${number}`,
      prerequisite: number === 1
        ? (index === 0 ? null : [levels[index - 1].id, 'r3'])
        : [id, `r${number - 1}`],
    })),
  }
}

export function completeColorRound(level, round) {
  completeGameRound(storageKey, level, round)
}
