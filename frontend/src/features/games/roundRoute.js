const level = '(easy|medium|hard|extreme)'
const patterns = [
  ['color', /^\/colors\/(?:(easy)\/|(medium|hard|extreme)_round)([1-3])$/],
  ['shape', new RegExp(`^/shapes/${level}shapes_r([1-3])$`)],
  ['quiz', new RegExp(`^/(animals|bodyparts|daysmonths|fruitsveg|opposites|weather|numbers)/${level}(animals|body|days|fruits|opp|weather|numbers)_r([1-3])\\.html$`)],
  ['letter', new RegExp(`^/letters/${level}letters_r([1-3])$`)],
]

export function getRoundRoute(pathname) {
  for (const [page, pattern] of patterns) {
    const match = pathname.match(pattern)
    if (!match) continue
    const round = Number(match.at(-1))
    if (page === 'color') return { page, level: match[1] ?? match[2], round }
    if (page !== 'quiz') return { page, level: match[1], round }
    const [, game, difficulty, stem] = match
    return stem === ({ bodyparts: 'body', daysmonths: 'days', fruitsveg: 'fruits', opposites: 'opp' }[game] ?? game) ? { page, game, level: difficulty, round } : null
  }
  return null
}
