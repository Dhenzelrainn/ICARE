export const securityFields = [
  { name: 'max_session_hours', label: 'Maximum session length', unit: 'hours', min: 1, max: 24, group: 'sessions' },
  { name: 'idle_timeout_minutes', label: 'Idle timeout', unit: 'minutes', min: 5, max: 60, group: 'sessions' },
  { name: 'max_failed_attempts', label: 'Attempts before lockout', unit: '', min: 3, max: 10, group: 'sign-ins' },
  { name: 'lockout_minutes', label: 'Lockout duration', unit: 'minutes', min: 5, max: 30, group: 'sign-ins' },
]

export function isSecurityPolicy(data) {
  return securityFields.every(({ name }) => Number.isInteger(data?.[name]))
    && Number.isSafeInteger(data?.revision)
}

export function validateSecurityValues(values) {
  const errors = {}
  for (const { name, min, max } of securityFields) {
    const text = String(values[name]).trim()
    const number = Number(text)
    if (!/^[0-9]+$/.test(text) || number < min || number > max) {
      errors[name] = `Enter a whole number from ${min} to ${max}.`
    }
  }
  return errors
}

export function formatSecurityPolicy(value) {
  if (!value) return null
  return securityFields
    .map(({ name, label, unit }) => `${label}: ${value[name]}${unit && ` ${unit}`}`)
    .join('; ')
}

export function securitySaveError(error) {
  if (error.status === 401) return 'Your session ended. Reload the page to sign in again.'
  if (error.status === 403) return 'Password confirmation failed. Check your password and try again.'
  if (error.status === 429) return error.message
  if (error.status === 409) return 'The security policy changed. Review the current values and save again.'
  if (error.status === 400) return 'Check the values and try again.'
  return 'The result could not be confirmed. Retry this same change to check its status.'
}
