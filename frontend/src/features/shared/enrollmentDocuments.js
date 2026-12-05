import { requestJson } from '../../lib/api.js'

// Mirrors shared/enrollment/documents.py, which checks the content itself.
export const MAX_FILE_BYTES = 5 * 1024 * 1024
export const MAX_FILES = 2
export const ACCEPTED_FILES = '.pdf,.jpg,.jpeg,.png'

export function fileProblem(file) {
  if (!/\.(pdf|jpe?g|png)$/i.test(file.name)) return 'Choose a PDF, JPG or PNG file.'
  if (file.size === 0 || file.size > MAX_FILE_BYTES) return 'Each file must be 5 MB or less.'
  return ''
}

export const documentStatus = ({ state, files, reason }) => ({
  accepted: 'Accepted',
  uploaded: `Sent, waiting for review (${files} of ${MAX_FILES} files)`,
  returned: `Returned: ${reason}`,
}[state] ?? 'To follow')

export const canAddFile = ({ state, files }) => state !== 'accepted' && files < MAX_FILES

export function sendFile(url, code, file) {
  const body = new FormData()
  body.append('code', code)
  body.append('file', file)
  return requestJson(url, {
    method: 'POST',
    headers: { 'X-CSRF-Token': document.querySelector('meta[name="csrf-token"]')?.content ?? '' },
    body,
  })
}

export const documentUrl = (assisted) => (
  assisted ? '/api/teacher/enrollment/documents' : '/api/public/enrollment/documents'
)
