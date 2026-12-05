// Mirrors public.enrollment_age_assessment; the server's answer is authoritative.
export function completedMonths(birthDate, cutoffDate) {
  const [by, bm, bd] = birthDate.split('-').map(Number)
  const [cy, cm, cd] = cutoffDate.split('-').map(Number)
  return (cy - by) * 12 + (cm - bm) - (cd < bd ? 1 : 0)
}

export function assessAge(birthDate, { age_cutoff_on: cutoff, programs }) {
  const months = completedMonths(birthDate, cutoff)
  const min = Math.min(...programs.map((program) => program.min_age_months))
  const max = Math.max(...programs.map((program) => program.max_age_months))
  const match = programs.find(
    (program) => months >= program.min_age_months && months <= program.max_age_months,
  )
  return {
    result: match ? 'eligible' : months < min ? 'underage' : months > max ? 'overage' : 'no_program',
    age_months: months,
    program: match?.name ?? null,
    age_cutoff_on: cutoff,
    min_age_months: min,
    max_age_months: max,
  }
}

export function formatDate(value) {
  return new Intl.DateTimeFormat('en-US', { dateStyle: 'long', timeZone: 'UTC' })
    .format(new Date(`${value}T00:00:00Z`))
}

const count = (value, unit) => `${value} ${unit}${value === 1 ? '' : 's'}`

export function formatAge(months) {
  if (months < 1) return 'less than 1 month'
  const years = Math.floor(months / 12)
  const rest = months % 12
  return [years && count(years, 'year'), rest && count(rest, 'month')].filter(Boolean).join(', ')
}

// A program covering one full year of age reads as that age.
export function formatAgeRange(min, max) {
  if (min % 12 === 0 && max === min + 11) return `${count(min / 12, 'year')} old`
  return `${formatAge(min)} to ${formatAge(max)}`
}

const titles = {
  eligible: 'Your child is within the age range',
  underage: 'Your child is below the age range',
  overage: 'Your child is above the age range',
  no_program: 'No program matches your child’s age',
}

export function eligibilityMessage(assessment, contact) {
  const {
    result, program, age_months: months, age_cutoff_on: cutoff,
    min_age_months: min, max_age_months: max,
  } = assessment
  const age = months < 0
    ? `Your child was not born yet on ${formatDate(cutoff)}, the age cutoff.`
    : `On ${formatDate(cutoff)}, the age cutoff, your child’s age is ${formatAge(months)}.`
  if (result === 'eligible') {
    return {
      title: titles.eligible,
      detail: `${age} The matching program is ${program}. This check is not an approval.`,
      review: null,
    }
  }
  return {
    title: titles[result],
    detail: `${age} This school year accepts ${formatAge(min)} to ${formatAge(max)}, so a standard application cannot be submitted.`,
    review: `To ask for an eligibility review, contact the municipality’s daycare enrollment Admin${contact ? `: ${contact}` : ''}. A review does not guarantee enrollment.`,
  }
}
