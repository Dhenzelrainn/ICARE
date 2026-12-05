// Field rules for the public application, mirroring shared/enrollment/validation.py.
// Flask decides; these only point the applicant at the field to correct.
const NAME = /^[\p{L}\p{M} '‘’\-‐‑.]+$/u
const SUFFIX = /^[\p{L}\p{M}0-9 '‘’\-‐‑.]+$/u
const GENERATION = /,?\s+(jr\.?|sr\.?|[ivx]+|[0-9]{1,2}(st|nd|rd|th)\.?)$/i
const LETTER = /\p{L}/u
const CONTROL = /[\p{Cc}\p{Cs}\p{Zl}\p{Zp}]/u

// field: [rule, longest value, required]
const rules = {
  first_name: ['name', 100, true],
  middle_name: ['initial', 0, false],
  last_name: ['name', 100, true],
  suffix: ['suffix', 20, false],
  sex: [['Female', 'Male'], 0, true],
  barangay: ['barangay', 100, true],
  address_line: ['line', 200, true],
  guardian_first_name: ['name', 60, true],
  guardian_middle_name: ['initial', 0, false],
  guardian_last_name: ['name', 60, true],
  guardian_suffix: ['suffix', 20, false],
  guardian_relationship: ['line', 50, true],
  guardian_mobile: ['mobile', 30, true],
  emergency_name: ['fullName', 150, true],
  emergency_relationship: ['line', 50, true],
  emergency_mobile: ['mobile', 30, true],
  allergies: ['text', 500, false],
  medical_conditions: ['text', 500, false],
  preferred_session: [['AM', 'PM'], 0, false],
}

export const messages = {
  required: 'This field is required.',
  name: 'Use letters, spaces, apostrophes, hyphens and periods only.',
  initial: 'Enter one letter only, for example B.',
  suffix: 'Enter a suffix such as Jr., III or 2nd.',
  choice: 'Choose one of the listed options.',
  barangay: 'Choose a barangay from the list.',
  barangayList: 'The barangay list has not loaded, so your barangay cannot be checked yet.',
  line: 'Enter this on one line, without special control characters.',
  mobile: 'Enter 09 and 9 more digits, or +639 and 9 more digits.',
  consent: 'Read and accept the current Privacy Notice.',
  birthDate: 'Enter a valid date of birth that is not in the future.',
  email: 'Enter a valid email address.',
  code: 'Enter the 6-digit code.',
}

const isName = (value) => NAME.test(value) && LETTER.test(value)

// The stored form of a nonblank value, or the trimmed input when it is not valid.
export function cleanValue(name, raw) {
  const value = String(raw ?? '').trim()
  const [rule] = rules[name]
  if (rule === 'initial') {
    const letter = value.normalize('NFC').replace(/\.$/, '')
    const upper = letter.toUpperCase()
    const valid = [...letter].length === 1 && [...upper].length === 1 && LETTER.test(letter)
    return valid ? `${upper}.` : value
  }
  if (rule === 'mobile') {
    const number = value.replace(/[ ()-]/g, '')
    return /^\+?[0-9 ()-]+$/.test(value) && /^(09|\+639)[0-9]{9}$/.test(number) ? number : value
  }
  return value
}

export function fieldError(name, raw, barangays = []) {
  const value = String(raw ?? '').trim()
  const [rule, limit, required] = rules[name]
  if (!value) return required ? messages.required : ''
  if (Array.isArray(rule)) return rule.includes(value) ? '' : messages.choice
  if (rule === 'initial') return /^.\.$/u.test(cleanValue(name, value)) ? '' : messages.initial
  // Code points, as the server and database count them.
  if ([...value].length > limit) return `Use ${limit} characters or fewer.`
  if (rule === 'name') return isName(value) ? '' : messages.name
  if (rule === 'fullName') return isName(value.replace(GENERATION, '')) ? '' : messages.name
  if (rule === 'suffix') return SUFFIX.test(value) && LETTER.test(value) ? '' : messages.suffix
  if (rule === 'mobile') {
    return /^(09|\+639)[0-9]{9}$/.test(cleanValue(name, value)) ? '' : messages.mobile
  }
  if (rule === 'barangay') {
    if (!barangays.length) return messages.barangayList
    return barangays.includes(value) ? '' : messages.barangay
  }
  const text = rule === 'text' ? value.replace(/[\r\n\t]/g, ' ') : value
  return CONTROL.test(text) ? messages.line : ''
}

// Errors for the named fields, in form order.
export function validateFields(names, values, barangays) {
  return Object.fromEntries(
    names
      .map((name) => [name, fieldError(name, values[name], barangays)])
      .filter(([, error]) => error),
  )
}

// The wizard step that shows a field: 0 eligibility, 1 child, 2 guardian, 3 documents,
// 4 review.
export function stepOf(name, sections) {
  if (name === 'birth_date') return 0
  if (name === 'privacy_consent') return 4
  const section = sections.find((entry) => entry.fields.some((field) => field.name === name))
  return section ? { Child: 1, 'Health and preference': 1 }[section.title] ?? 2 : 4
}

export const emailError = (email) => {
  const value = email.trim()
  return value.length <= 254 && /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(value) ? '' : messages.email
}

export const codeError = (code) => (/^[0-9]{6}$/.test(code.trim()) ? '' : messages.code)
