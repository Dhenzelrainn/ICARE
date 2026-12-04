const maxDurationMs = 72 * 60 * 60 * 1000
const manilaTime = new Intl.DateTimeFormat('en-US', {
  timeZone: 'Asia/Manila', dateStyle: 'long', timeStyle: 'short',
})
const isInstant = (value) => typeof value === 'string' && !Number.isNaN(Date.parse(value))

export function isMaintenanceState(data) {
  if (data?.timezone !== 'Asia/Manila' || !Number.isSafeInteger(data.revision)) return false
  if (data.state === 'off') return data.window === null
  return (data.state === 'scheduled' || data.state === 'active')
    && isInstant(data.window?.starts_at)
    && isInstant(data.window?.ends_at)
}

// Manila has no daylight saving, so its offset is fixed.
export function toManilaInput(instant) {
  return new Date(Date.parse(instant) + 8 * 3600 * 1000).toISOString().slice(0, 16)
}

export function fromManilaInput(value) {
  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(value)) return null
  const instant = `${value}:00+08:00`
  return isInstant(instant) ? instant : null
}

export const formatManila = (instant) => manilaTime.format(new Date(instant))

export function validateWindow({ startNow, startsAt, endsAt }, now = Date.now()) {
  const errors = {}
  const starts = startNow ? now : Date.parse(fromManilaInput(startsAt) ?? '')
  const ends = Date.parse(fromManilaInput(endsAt) ?? '')
  if (Number.isNaN(starts)) errors.startsAt = 'Enter a start date and time.'
  else if (!startNow && starts <= now) errors.startsAt = 'The start must be in the future.'
  if (Number.isNaN(ends)) errors.endsAt = 'Enter an end date and time.'
  else if (startNow && ends <= now) errors.endsAt = 'The end must be in the future.'
  else if (ends <= starts) errors.endsAt = 'The end must be after the start.'
  else if (ends - starts > maxDurationMs) errors.endsAt = 'A window can last at most 72 hours.'
  return errors
}

export function maintenanceFields({
  action, startsAt, endsAt, revision, mutationId, password, csrf,
}) {
  return {
    ...(action !== 'cancel' && { start_now: String(action === 'start_now') }),
    ...(action === 'schedule' && { starts_at: fromManilaInput(startsAt) }),
    ...(action !== 'cancel' && { ends_at: fromManilaInput(endsAt) }),
    expected_revision: String(revision),
    mutation_id: mutationId,
    password,
    csrf_token: csrf,
  }
}

// Anything but a clear rejection may have changed the stored window.
export const needsReload = (error) => ![400, 403, 429].includes(error.status)

export function maintenanceSaveError(error) {
  if (error.status === 401) return 'Your session ended. Reload the page to sign in again.'
  if (error.status === 403) return 'Password confirmation failed. Check your password and try again.'
  if (error.status === 400 || error.status === 409 || error.status === 429) return error.message
  return 'The result could not be confirmed. Check the current window below before trying again.'
}

export function formatMaintenanceWindow(value) {
  if (!value) return null
  if (!value.starts_at) return 'No window'
  return `${formatManila(value.starts_at)} to ${formatManila(value.ends_at)} (Asia/Manila)`
}
