export const MAX_BODY_LENGTH = 20000

// Code points after one line-ending style, matching Flask and Postgres.
export const bodyLength = (body) => [...body.replace(/\r\n?/g, '\n')].length

export function validateBody(body) {
  if (!body.trim()) return 'Enter the notice text.'
  if (bodyLength(body) > MAX_BODY_LENGTH) return 'The notice can be at most 20,000 characters.'
  return ''
}

const isVersionRow = (value) => Number.isSafeInteger(value?.version)
  && typeof value.published_at === 'string'
  && !Number.isNaN(Date.parse(value.published_at))

export const isPublication = (value) => isVersionRow(value) && typeof value.body === 'string'

export const isNoticeState = (value) => Number.isSafeInteger(value?.revision)
  && (value.draft_body === null || typeof value.draft_body === 'string')
  && (value.published === null || isPublication(value.published))

export const isVersionPage = (value) => Array.isArray(value?.versions)
  && value.versions.every(isVersionRow)
  && (value.next_cursor === null || Number.isSafeInteger(value.next_cursor))

export function privacyNoticeFields({
  action, body, revision, mutationId, password, csrf,
}) {
  return {
    ...(action === 'draft' && { body }),
    expected_revision: String(revision),
    mutation_id: mutationId,
    ...(action === 'publish' && { password }),
    csrf_token: csrf,
  }
}

// Anything but a clear rejection may have changed what is stored.
export const needsReload = (error) => ![400, 403, 413, 429].includes(error.status)

export function privacyNoticeSaveError(error) {
  if (error.status === 401) return 'Your session ended. Reload the page to sign in again.'
  if (error.status === 403) return 'Password confirmation failed. Check your password and try again.'
  if ([400, 409, 413, 429].includes(error.status)) return error.message
  return 'The result could not be confirmed. Check the current status below before trying again.'
}

export const publicReadFailure = (error) => (error.status === 404 ? 'unpublished' : 'unavailable')

const publishedTime = new Intl.DateTimeFormat('en-US', {
  timeZone: 'Asia/Manila', dateStyle: 'long', timeStyle: 'short',
})

export const formatPublishedAt = (instant) => `${publishedTime.format(new Date(instant))} (Asia/Manila)`

export function formatPrivacyNotice(value) {
  if (!value) return null
  if (value.action === 'published') return `Published version ${value.version}`
  if (value.action === 'draft_saved') return `Draft saved (revision ${value.revision})`
  if ('version' in value) return value.version ? `Version ${value.version}` : 'Not published'
  return value.sha256 ? `Draft revision ${value.revision}` : 'No draft'
}

// Held outside React so that switching Settings sections cannot drop typed text.
export const unsavedNotice = { text: null }

export function warnBeforeLeaving(event) {
  if (unsavedNotice.text !== null) event.preventDefault()
}
