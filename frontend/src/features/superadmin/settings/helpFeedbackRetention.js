export const helpFeedbackRetentionBounds = { min: 90, max: 365 }

export function isHelpFeedbackRetentionPolicy(value) {
  return Number.isInteger(value?.active_days)
    && Number.isSafeInteger(value.revision)
    && (value.pending_days === null
      ? value.pending_effective_at === null
      : Number.isInteger(value.pending_days)
        && typeof value.pending_effective_at === 'string')
}

export function isHelpFeedbackRetentionPreview(value, days, revision) {
  return value?.requested_days === days
    && value.revision === revision
    && Number.isInteger(value.affected_count)
    && value.affected_count >= 0
    && Number.isFinite(Date.parse(value.effective_at))
    && typeof value.preview_receipt === 'string'
    && value.preview_receipt.length > 0
}

export function parseHelpFeedbackRetentionDays(text) {
  const days = /^\d+$/.test(text) ? Number(text) : Number.NaN
  const { min, max } = helpFeedbackRetentionBounds
  return days >= min && days <= max ? days : null
}

export function describeRetentionImpact(preview) {
  const reports = preview.affected_count === 1
    ? '1 resolved Admin or Teacher report'
    : `${preview.affected_count} resolved Admin or Teacher reports`
  return `${reports} would newly pass the retention cutoff. Reports have no attached files.`
}

export function helpFeedbackRetentionError(error) {
  if (error.status === 403) return 'Password confirmation failed. Check your password and try again.'
  if (error.status === 409) return 'The policy or affected reports changed. Preview the change again.'
  if (error.status === 429) return error.message
  return 'The request could not be completed. Try again.'
}
