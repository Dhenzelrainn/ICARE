// One capital letter and a dot. Deleting the dot clears the field instead of putting it back.
export function formatInitial(value, previous = '') {
  if (previous && value === previous.slice(0, -1)) return ''
  const letter = value.match(/\p{L}/u)?.[0]
  return letter ? `${letter.toLocaleUpperCase('en-PH')}.` : ''
}
