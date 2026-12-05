import assert from 'node:assert/strict'
import test from 'node:test'
import { applicationFields, applicationSections } from './enrollmentApplication.js'
import { cleanValue, codeError, emailError, fieldError, stepOf, validateFields } from './enrollmentValidation.js'

const ok = (name, value, list) => assert.equal(fieldError(name, value, list), '', `${name}: ${value}`)
const bad = (name, value, list) => assert.notEqual(fieldError(name, value, list), '', `${name}: ${value}`)

test('every application field has a rule, and blank optional fields pass', () => {
  for (const field of applicationFields) {
    assert.equal(Boolean(fieldError(field.name, '   ', [])), Boolean(field.required), field.name)
  }
})

test('names keep Unicode letters and refuse digits and control characters', () => {
  for (const value of ['Muñoz', 'Dela Cruz', 'O’Brien', "D'Souza", 'Anne-Marie', 'Ma. Luisa', 'Muñoz']) {
    ok('first_name', value)
  }
  for (const value of ['Ana2', '...', 'Ana\u0007', 'Ana_Cruz']) bad('last_name', value)
  ok('first_name', 'a'.repeat(100))
  bad('first_name', 'a'.repeat(101))
  ok('guardian_first_name', '𠮷'.repeat(60))
  bad('guardian_first_name', 'a'.repeat(61))
  ok('emergency_name', 'Juan Cruz III')
  ok('emergency_name', 'Juan Cruz, 2nd')
  bad('emergency_name', 'Juan 2 Cruz')
})

test('an initial is one letter, and a pasted name is refused, not shortened', () => {
  assert.equal(cleanValue('middle_name', ' b '), 'B.')
  assert.equal(cleanValue('guardian_middle_name', 'ñ.'), 'Ñ.')
  for (const value of ['Bautista', 'AB', '2', '.', 'ß']) {
    bad('middle_name', value)
    assert.equal(cleanValue('middle_name', value), value)
  }
})

test('suffixes, choices, addresses and notes', () => {
  for (const value of ['Jr.', 'Sr.', 'III', '2nd']) ok('suffix', value)
  for (const value of ['..', '22', 'Jr!']) bad('guardian_suffix', value)
  ok('sex', 'Female')
  bad('sex', 'female')
  ok('preferred_session', '')
  bad('preferred_session', 'Noon')
  ok('address_line', 'Block 4 Lot 7')
  bad('address_line', 'Purok 2\nPila')
  ok('allergies', 'Peanuts (2x)\nDust')
  bad('allergies', 'a'.repeat(501))
  ok('barangay', 'Aplaya', ['Aplaya'])
  bad('barangay', 'Apla', ['Aplaya'])
  bad('barangay', 'Aplaya', [])
})

test('mobile numbers are checked before separators are removed', () => {
  for (const value of ['09171234567', '+63 (917) 123-4567']) ok('guardian_mobile', value)
  assert.equal(cleanValue('guardian_mobile', ' +63 (917) 123-4567 '), '+639171234567')
  for (const value of ['091712345678', '0917123456', 'abc09171234567', '++639171234567', '0917+1234567', '639171234567']) {
    bad('emergency_mobile', value)
    assert.equal(cleanValue('emergency_mobile', value), value)
  }
})

test('errors come back in form order and map to their step', () => {
  const errors = validateFields(['first_name', 'sex'], { first_name: ' ', sex: 'x' })
  assert.deepEqual(Object.keys(errors), ['first_name', 'sex'])
  assert.deepEqual(
    ['birth_date', 'allergies', 'emergency_mobile', 'privacy_consent'].map((name) => stepOf(name, applicationSections)),
    [0, 1, 2, 4],
  )
})

test('email and code formats', () => {
  assert.equal(emailError(' a@b.test '), '')
  assert.ok(emailError(`${'a'.repeat(250)}@b.test`))
  assert.equal(codeError('012345'), '')
  assert.ok(codeError('1234567'))
})
