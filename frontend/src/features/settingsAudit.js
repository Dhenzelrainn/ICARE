export const retentionMinimumDays = 180
export const retentionMaximumDays = 1095

export function parseRetentionDays(value) {
  if (typeof value !== 'string' || !/^\d+$/.test(value)) return null
  const days = Number(value)
  if (
    !Number.isSafeInteger(days)
    || days < retentionMinimumDays
    || days > retentionMaximumDays
  ) {
    return null
  }
  return days
}

export function getInitialRetentionDays(policy) {
  if (Number.isInteger(policy?.pending_days)) return policy.pending_days
  if (Number.isInteger(policy?.active_days)) return policy.active_days
  return 365
}

export function isRetentionReviewDisabled(policy, retentionDays, busy = false) {
  return busy
    || policy === null
    || retentionDays === null
    || retentionDays === getInitialRetentionDays(policy)
}
