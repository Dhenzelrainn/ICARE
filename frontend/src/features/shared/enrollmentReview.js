// How the review step shows answers. Display only: the sent values are not changed here.
export const fullName = (...parts) => parts.map((part) => part?.trim()).filter(Boolean).join(' ')

// Grouped digits are easier to proofread. Anything unexpected is shown as typed.
export function displayMobile(raw = '') {
  const number = raw.replace(/[\s()-]/g, '')
  const parts = number.match(/^(09\d{2})(\d{3})(\d{4})$/) ?? number.match(/^(\+63)(9\d{2})(\d{3})(\d{4})$/)
  return parts ? parts.slice(1).join(' ') : raw
}

// 0917… and +63 917… are the same phone.
export function sameMobile(first = '', second = '') {
  const local = (raw) => raw.replace(/[\s()-]/g, '').replace(/^\+63/, '0')
  return Boolean(local(first)) && local(first) === local(second)
}
