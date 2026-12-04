import { requestJson } from '../../../lib/api.js'

const accountPath = '/api/superadmin/account'
const photoTypes = ['image/jpeg', 'image/png', 'image/webp']
const maxPhotoBytes = 5 * 1024 * 1024
const textFields = [
  'first_name',
  'middle_name',
  'last_name',
  'contact_number',
  'contact_email',
]

export const photoAccept = photoTypes.join(',')

function readAccount(response) {
  const account = response?.data
  if (
    !account
    || [...textFields, 'username', 'role'].some((key) => typeof account[key] !== 'string')
    || typeof account.has_photo !== 'boolean'
    || typeof account.has_cover !== 'boolean'
    || !Number.isInteger(account.version)
  ) {
    throw new Error('The account response is invalid.')
  }
  return account
}

export async function getSuperAdminAccount(sendRequest = requestJson, options = {}) {
  return readAccount(await sendRequest(accountPath, options))
}

// images: { photo: { file, remove }, cover: { file, remove } }
export async function saveSuperAdminAccount(
  { values, version, images },
  csrfToken,
  sendRequest = requestJson,
) {
  const body = new FormData()
  body.set('csrf_token', csrfToken)
  body.set('version', String(version))
  for (const field of textFields) body.set(field, values[field])
  for (const [kind, { file, remove }] of Object.entries(images)) {
    body.set(`${kind}_action`, file ? 'replace' : remove ? 'remove' : 'keep')
    if (file) body.set(kind, file)
  }
  return readAccount(await sendRequest(accountPath, { method: 'PUT', body }))
}

async function postAction(action, body, csrfToken, sendRequest) {
  const response = await sendRequest(`${accountPath}/${action}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrfToken },
    body: JSON.stringify(body),
  })
  if (response?.data?.signed_out !== true) {
    throw new Error('The account response is invalid.')
  }
}

export function updatePassword(passwords, csrfToken, sendRequest = requestJson) {
  return postAction('password', passwords, csrfToken, sendRequest)
}

export function deactivateAccount(password, csrfToken, sendRequest = requestJson) {
  return postAction('deactivate', { password }, csrfToken, sendRequest)
}

// Flask enforces these too; this only gives the answer before a round trip.
export function passwordProblem({ current_password, new_password, confirm_password }) {
  if (!current_password || !new_password || !confirm_password) {
    return 'Fill in all three password fields.'
  }
  if (new_password.length < 8 || new TextEncoder().encode(new_password).length > 72) {
    return 'Use a new password of 8 to 72 characters.'
  }
  if (new_password !== confirm_password) return 'The new passwords do not match.'
  if (new_password === current_password) {
    return 'Choose a password different from your current one.'
  }
  return ''
}

export function requestErrorMessage(error) {
  if (error.status === 401) return 'Your session ended. Sign in again, then retry.'
  if (error.status) return error.message
  return 'The request could not be sent. Check your connection and try again.'
}

// Flask checks the decoded image again; this only avoids a pointless upload.
export function photoFileError(file) {
  if (!photoTypes.includes(file.type)) return 'Choose a JPEG, PNG, or WebP photo.'
  if (file.size === 0) return 'That file is empty. Choose another photo.'
  if (file.size > maxPhotoBytes) return 'Choose a photo of 5 MB or smaller.'
  return ''
}

export function fullNameOf({ first_name, middle_name, last_name }) {
  return [first_name, middle_name, last_name].filter(Boolean).join(' ')
}

export function initialsOf({ first_name, last_name }) {
  return [first_name, last_name]
    .map((name) => [...name.trim()][0]?.toUpperCase() ?? '')
    .join('')
}

export function accountImageUrl(kind, version) {
  return `${accountPath}/${kind}?v=${version}`
}
