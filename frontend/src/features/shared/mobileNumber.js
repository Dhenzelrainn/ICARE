// Philippine mobile numbers: 09XXXXXXXXX or +639XXXXXXXXX. The server checks the same rule.
export const MOBILE_PATTERN = '(09|\\+639)[0-9]{9}'
export const MOBILE_HINT = '11 digits starting with 09, or +63 format. Example: 09171234567.'

// Typed or pasted text: digits and a leading plus only, cut at the longest valid length.
export function formatMobile(value) {
  const digits = value.replace(/\D/g, '')
  return value.trimStart().startsWith('+') ? `+${digits.slice(0, 12)}` : digits.slice(0, 11)
}

export const isMobile = (value) => new RegExp(`^(?:${MOBILE_PATTERN})$`).test(value)
