import { cleanValue } from './enrollmentValidation.js'

// The approved application fields. Names match the API. Limits live in enrollmentValidation.js:
// a browser maxLength would cut an invalid paste into a valid-looking value.
const mobile = { type: 'tel', inputMode: 'tel', hint: '11 digits starting with 09, or +63 format. Example: 09171234567.' }

export const applicationSections = [
  {
    title: 'Child',
    fields: [
      { name: 'first_name', label: 'First name', required: true },
      { name: 'middle_name', label: 'Middle initial' },
      { name: 'last_name', label: 'Last name', required: true },
      { name: 'suffix', label: 'Suffix' },
      { name: 'sex', label: 'Sex', required: true, options: ['Female', 'Male'] },
      { name: 'barangay', label: 'Barangay', required: true, place: true },
      { name: 'address_line', label: 'House number and street', required: true, wide: true },
    ],
  },
  {
    title: 'Guardian',
    fields: [
      { name: 'guardian_first_name', label: 'First name', required: true },
      { name: 'guardian_middle_name', label: 'Middle initial' },
      { name: 'guardian_last_name', label: 'Last name', required: true },
      { name: 'guardian_suffix', label: 'Suffix' },
      { name: 'guardian_relationship', label: 'Relationship to the child', required: true },
      { name: 'guardian_mobile', label: 'Guardian’s mobile number', required: true, ...mobile },
    ],
  },
  {
    title: 'Emergency contact',
    fields: [
      { name: 'emergency_name', label: 'Contact’s full name', required: true, wide: true },
      { name: 'emergency_relationship', label: 'Contact’s relationship to the child', required: true },
      { name: 'emergency_mobile', label: 'Contact’s mobile number', required: true, ...mobile },
    ],
  },
  {
    title: 'Health and preference',
    fields: [
      { name: 'allergies', label: 'Allergies', long: true },
      { name: 'medical_conditions', label: 'Medical conditions', long: true },
      { name: 'preferred_session', label: 'Preferred session', options: ['AM', 'PM'], wide: true },
    ],
  },
]

export const applicationFields = applicationSections.flatMap((section) => section.fields)

export const emptyApplication = () => Object.fromEntries(
  applicationFields.map((field) => [field.name, '']),
)

export function toSubmission(values, birthDate, privacyVersion, consent) {
  return {
    ...Object.fromEntries(applicationFields.map(({ name }) => [name, cleanValue(name, values[name])])),
    birth_date: birthDate,
    privacy_version: privacyVersion,
    privacy_consent: consent === true,
  }
}
