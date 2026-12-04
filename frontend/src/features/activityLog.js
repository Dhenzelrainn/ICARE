export function filterActivityEvents(events, role) {
  return role === 'all'
    ? events
    : events.filter((event) => event.actor_role === role)
}

export function getActivityDetailsPath(event) {
  if (event.source === 'settings') {
    return `/api/superadmin/activity/settings/${encodeURIComponent(event.id)}`
  }
  return `/api/superadmin/activity/${encodeURIComponent(event.id)}`
}
