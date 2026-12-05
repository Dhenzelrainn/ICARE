import assert from 'node:assert/strict'
import test from 'node:test'
import { applicationFields, emptyApplication, toSubmission } from './enrollmentApplication.js'

test('a submission carries exactly the fields the server accepts', () => {
  const body = toSubmission({ ...emptyApplication(), municipality: 'old draft' }, '2023-06-15', 2)

  assert.deepEqual(Object.keys(body).sort(), [
    'address_line', 'allergies', 'barangay', 'birth_date', 'emergency_mobile',
    'emergency_name', 'emergency_relationship', 'first_name', 'guardian_first_name',
    'guardian_last_name', 'guardian_middle_name', 'guardian_mobile',
    'guardian_relationship', 'guardian_suffix', 'last_name', 'medical_conditions',
    'middle_name', 'preferred_session', 'privacy_consent', 'privacy_version', 'sex',
    'suffix',
  ])
  assert.equal(body.privacy_version, 2)
})

test('only the approved fields are optional', () => {
  assert.deepEqual(
    applicationFields.filter((field) => !field.required).map((field) => field.name),
    ['middle_name', 'suffix', 'guardian_middle_name', 'guardian_suffix', 'allergies', 'medical_conditions', 'preferred_session'],
  )
})

test('consent is sent as the checkbox state, and values are cleaned', () => {
  const values = { ...emptyApplication(), first_name: ' Ana ', middle_name: 'b', guardian_mobile: '0917 123-4567' }
  const body = toSubmission(values, '2023-06-15', 2, false)

  assert.equal(body.privacy_consent, false)
  assert.equal(toSubmission(values, '2023-06-15', 2, true).privacy_consent, true)
  assert.deepEqual(
    [body.first_name, body.middle_name, body.guardian_mobile],
    ['Ana', 'B.', '09171234567'],
  )
})
