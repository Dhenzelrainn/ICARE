import assert from 'node:assert/strict'
import test from 'node:test'
import {
  assessAge, completedMonths, eligibilityMessage, formatAge, formatAgeRange,
} from './enrollment.js'

const portal = {
  age_cutoff_on: '2026-06-15',
  programs: [
    { name: 'Pre-Kindergarten 1', min_age_months: 36, max_age_months: 47 },
    { name: 'Pre-Kindergarten 2', min_age_months: 48, max_age_months: 59 },
  ],
}

test('completed months match the database boundaries at the cutoff', () => {
  for (const [birth, months, result, program] of [
    ['2023-06-16', 35, 'underage', null],
    ['2023-06-15', 36, 'eligible', 'Pre-Kindergarten 1'],
    ['2022-06-16', 47, 'eligible', 'Pre-Kindergarten 1'],
    ['2022-06-15', 48, 'eligible', 'Pre-Kindergarten 2'],
    ['2021-06-16', 59, 'eligible', 'Pre-Kindergarten 2'],
    ['2021-06-15', 60, 'overage', null],
  ]) {
    assert.equal(completedMonths(birth, portal.age_cutoff_on), months, birth)
    const assessment = assessAge(birth, portal)
    assert.deepEqual([assessment.result, assessment.program], [result, program], birth)
  }
})

test('age ranges come only from configuration', () => {
  const custom = {
    age_cutoff_on: '2027-01-01',
    programs: [{ name: 'A', min_age_months: 24, max_age_months: 29 },
      { name: 'B', min_age_months: 40, max_age_months: 50 }],
  }
  assert.equal(assessAge('2025-01-01', custom).result, 'eligible')
  assert.equal(assessAge('2024-01-01', custom).result, 'no_program')
})

test('messages explain the limit and never promise an exception', () => {
  const under = eligibilityMessage(assessAge('2023-06-16', portal), null)
  assert.match(under.title, /below the age range/)
  assert.match(under.detail, /June 15, 2026[^.]*2 years, 11 months/)
  assert.match(under.detail, /3 years to 4 years, 11 months/)
  assert.match(under.review, /municipality.*enrollment Admin/)
  assert.match(under.review, /does not guarantee enrollment/)

  const over = eligibilityMessage(assessAge('2021-06-15', portal), 'Room 2, Municipal Hall')
  assert.match(over.title, /above the age range/)
  assert.match(over.review, /Room 2, Municipal Hall/)

  const ok = eligibilityMessage(assessAge('2023-06-15', portal), null)
  assert.equal(ok.review, null)
  assert.match(ok.title, /within the age range/)
})

test('ages read in years and months', () => {
  assert.deepEqual(
    [0, 1, 11, 12, 36, 37, 59].map(formatAge),
    ['less than 1 month', '1 month', '11 months', '1 year', '3 years', '3 years, 1 month', '4 years, 11 months'],
  )
  assert.equal(formatAgeRange(36, 47), '3 years old')
  assert.equal(formatAgeRange(24, 29), '2 years to 2 years, 5 months')
})

test('a birth date after the cutoff never shows a negative age', () => {
  const message = eligibilityMessage(assessAge('2026-12-05', portal), null)
  assert.match(message.detail, /not born yet on June 15, 2026/)
  assert.doesNotMatch(message.detail, /-\d/)
})
