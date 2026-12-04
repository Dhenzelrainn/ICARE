const profileFields = ['username', 'role', 'status']

function hasExactKeys(value, fields) {
  return (
    value !== null
    && typeof value === 'object'
    && !Array.isArray(value)
    && Object.keys(value).length === fields.length
    && fields.every((field) => Object.hasOwn(value, field))
  )
}

export function isAdminProfilePayload(payload) {
  if (!hasExactKeys(payload, ['data']) || !hasExactKeys(payload.data, profileFields)) {
    return false
  }

  return (
    typeof payload.data.username === 'string'
    && payload.data.username.trim().length > 0
    && payload.data.role === 'Admin'
    && payload.data.status === 'Active'
  )
}
