import assert from 'node:assert/strict'
import test from 'node:test'
import {
  buildRegistrationReview,
  formatBirthDate,
  getAge,
  getTodayInputValue,
  validateRegistrationStep,
} from './adminRegistration.js'

const TODAY = new Date(2026, 10, 26, 12)

test('registration date helpers use local calendar dates and calculate age', () => {
  assert.equal(getTodayInputValue(TODAY), '2026-11-26')
  assert.equal(getAge('2000-11-27', TODAY), 25)
  assert.equal(getAge('2000-11-25', TODAY), 26)
  assert.equal(getAge('2027-01-01', TODAY), '')
  assert.equal(formatBirthDate('2020-01-02'), 'January 2, 2020')
})

test('personal step reports field-level errors and rejects a future birth date', () => {
  assert.deepEqual(
    validateRegistrationStep(1, {
      first_name: '',
      surname: '',
      email: 'not-an-email',
      mobile: '123',
      birth_date: '2027-01-01',
      gender: '',
    }, TODAY),
    {
      first_name: 'First name is required.',
      surname: 'Surname is required.',
      email: 'Enter a valid email address.',
      mobile: 'Enter a number starting with 09 (11 digits) or +63.',
      birth_date: 'Birth date cannot be in the future.',
      gender: 'Select an option.',
    },
  )
})

test('address step requires a barangay', () => {
  assert.deepEqual(
    validateRegistrationStep(2, { barangay: '' }, TODAY),
    { barangay: 'Select an option.' },
  )
})

test('account step keeps username optional and requires matching passwords', () => {
  assert.deepEqual(
    validateRegistrationStep(4, {
      username: '',
      password: 'local-only',
      confirm_password: 'different',
    }, TODAY),
    { confirm_password: 'Passwords must match.' },
  )
})

test('registration review hides password values and excludes confirmation', () => {
  const review = buildRegistrationReview({
    first_name: 'Preview',
    middle_name: '',
    surname: 'Tester',
    email: 'preview@example.test',
    mobile: '09123456789',
    birth_date: '2000-01-01',
    age: 26,
    gender: 'Other',
    barangay: 'Sample Barangay',
    street: 'Sample Street',
    username: 'preview.only',
    password: 'local-only-password',
    confirm_password: 'local-only-password',
  }, 'local-only-photo.png')

  assert.equal(review.personal.name, 'Preview Tester')
  assert.equal(review.personal.photo, 'local-only-photo.png')
  assert.equal(review.account.password, 'Hidden for privacy')
  assert.equal(Object.hasOwn(review.account, 'confirm_password'), false)
  assert.equal(
    JSON.stringify(review).includes('local-only-password'),
    false,
  )
})
