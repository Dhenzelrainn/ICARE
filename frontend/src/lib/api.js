export async function requestJson(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    credentials: 'same-origin',
    headers: {
      Accept: 'application/json',
      ...options.headers,
    },
  })

  let body
  let parsed = false
  try {
    body = await response.json()
    parsed = true
  } catch {
    body = null
  }

  if (!response.ok) {
    const message = typeof body?.error === 'string' && body.error.trim()
      ? body.error
      : 'The request could not be completed.'
    const error = new Error(message)
    error.status = response.status
    error.fieldErrors = body?.field_errors
    throw error
  }

  if (!parsed) {
    throw new Error('The server returned an invalid JSON response.')
  }

  return body
}
