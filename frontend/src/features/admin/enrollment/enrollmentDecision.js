const byName = (a, b) => `${a.section} ${a.name}`.localeCompare(`${b.section} ${b.name}`)

// The preferred session while it has a seat, otherwise whichever batch has the most.
export function suggestBatch(batches, preference) {
  const open = batches.filter((batch) => batch.slots_left > 0)
  const preferred = open.filter((batch) => batch.session_period === preference)
  const pool = preferred.length ? preferred : open
  return [...pool].sort((a, b) => b.slots_left - a.slots_left || byName(a, b))[0] ?? null
}

export function batchLabel({ section, name, session_period, slots_left }) {
  const seats = slots_left > 0 ? `${slots_left} ${slots_left === 1 ? 'slot' : 'slots'} left` : 'full'
  return `${section} ${name} (${session_period}), ${seats}`
}
