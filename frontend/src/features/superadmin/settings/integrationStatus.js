const statuses = ['healthy', 'unavailable', 'not_configured']

export function isIntegrationStatuses(value) {
  return Object.keys(value ?? {}).sort().join(',') === 'redis,supabase'
    && Object.values(value).every((row) => (
      Object.keys(row ?? {}).join(',') === 'status'
      && statuses.includes(row.status)
    ))
}
