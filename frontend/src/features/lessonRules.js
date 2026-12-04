// Fruits & Vegetables, Days & Months and Body Parts rules, taken from their original rounds.
// allowed: mistakes shown on screen. failAt: the mistake that ends the round.
// retry: a missed item is asked again instead of skipped.
const rules = (seconds, allowed, failAt, retry, timeout, failed) =>
  ({ seconds, allowed, failAt, retry, timeout, failed })

export const lessonRules = {
  fruitsveg: {
    easy: rules(null, null, Infinity, false, '', ''),
    medium: rules(15, 2, 2, false, 'Ubos na ang oras!', 'Talo! Subukan muli.'),
    hard: rules(10, 1, 1, true, "Time's up!", 'Talo! Subukan muli.'),
    extreme: rules(10, 1, 1, true, "Time's up!", 'Ubos tries — subukan muli.'),
  },
  daysmonths: {
    easy: rules(20, 3, 4, true, 'Ubos ang oras!', 'Tapos! Subukan muli.'),
    medium: rules(15, 3, 3, true, 'Ubos oras!', 'Subukan muli.'),
    hard: rules(10, 1, 2, true, "Time's up!", 'Talo! Subukan muli.'),
    extreme: rules(10, 1, 2, true, 'Ubos oras!', 'Talo ka — subukan muli.'),
  },
  bodyparts: {
    easy: rules(20, 3, 3, true, 'Ubos oras!', 'Talo! Subukan muli.'),
    medium: rules(20, 3, 3, true, "Time's up!", 'Talo! Subukan muli.'),
    hard: rules(10, 1, 1, true, "Time's up!", 'Talo! Subukan muli.'),
    extreme: rules(10, 0, 1, true, 'Ubos ang oras!', 'Talo! Subukan muli.'),
  },
}

export function lessonPrompt(game, level, round) {
  if (game === 'fruitsveg') {
    if (level === 'hard') return 'Piliin ang tamang sagot.'
    if (level === 'extreme') return 'Anong prutas o gulay ito?'
    return 'Alin dito ang tamang prutas?'
  }
  if (level === 'easy') return 'Anong bahagi ng katawan ito?'
  return `${level === 'hard' && round > 1 ? 'Aling' : 'Anong'} parte ng katawan ito?`
}
