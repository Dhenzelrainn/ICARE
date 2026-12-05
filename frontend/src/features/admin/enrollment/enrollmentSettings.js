// Form state keeps what the inputs hold (strings); the payload keeps what the API takes.
export const emptyProgram = { name: '', min_age_months: '', max_age_months: '' }
export const emptyBatch = { id: null, section: '', name: '', session_period: 'AM', capacity: '' }

// Changing one of these means the municipality has to be confirmed again.
const confirmedRules = new Set(['age_cutoff_on', 'programs', 'requirements'])

export function toForm(year) {
  const text = (value) => value ?? ''
  return {
    name: text(year?.name),
    starts_on: text(year?.starts_on),
    ends_on: text(year?.ends_on),
    age_cutoff_on: text(year?.age_cutoff_on),
    opens_at: text(year?.opens_at),
    closes_at: text(year?.closes_at),
    eligibility_contact: text(year?.eligibility_contact),
    enabled: Boolean(year?.enabled),
    confirmed: Boolean(year?.confirmed),
    programs: (year?.programs ?? []).map((program) => ({
      name: program.name,
      min_age_months: String(program.min_age_months),
      max_age_months: String(program.max_age_months),
    })),
    // A year never configured starts with the birth certificate required.
    requirements: year?.requirements?.length
      ? year.requirements.filter((item) => item.is_required).map((item) => item.code)
      : ['birth_certificate'],
    batches: (year?.batches ?? []).map((batch) => ({
      ...batch,
      session_period: text(batch.session_period),
      capacity: batch.capacity === null ? '' : String(batch.capacity),
    })),
  }
}

export function changeForm(form, field, value) {
  return {
    ...form,
    [field]: value,
    ...(confirmedRules.has(field) && { confirmed: false }),
  }
}

const wholeNumber = (value) => (/^\d+$/.test(value) ? Number(value) : null)

export function toPayload(year, form) {
  return {
    school_year_id: year?.school_year_id ?? null,
    revision: year?.revision ?? 0,
    settings: {
      ...form,
      programs: form.programs.map((program) => ({
        name: program.name,
        min_age_months: wholeNumber(program.min_age_months),
        max_age_months: wholeNumber(program.max_age_months),
      })),
      batches: form.batches.map(({ id, section, name, session_period, capacity }) => ({
        id,
        section,
        name,
        session_period: session_period || null,
        capacity: wholeNumber(capacity),
      })),
    },
  }
}
