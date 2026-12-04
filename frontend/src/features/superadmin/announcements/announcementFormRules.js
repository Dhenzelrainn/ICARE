export const ANNOUNCEMENT_STATUS_FILTERS = [
  ['all', 'All statuses'],
  ['draft', 'Draft'],
  ['scheduled', 'Scheduled'],
  ['published', 'Published'],
  ['expired', 'Expired'],
  ['archived', 'Archived'],
]

const MAX_ATTACHMENTS = 5
const MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024
const MAX_TOTAL_ATTACHMENT_BYTES = 50 * 1024 * 1024

export function validateAttachmentSelection(files) {
  if (!Array.isArray(files)) return 'Choose valid files.'
  if (files.length > MAX_ATTACHMENTS) {
    return `Choose no more than ${MAX_ATTACHMENTS} files.`
  }
  if (files.some(({ size }) => !Number.isSafeInteger(size) || size < 0)) {
    return 'Choose valid files.'
  }
  if (files.some(({ size }) => size > MAX_ATTACHMENT_BYTES)) {
    return 'Each file must be 10 MiB or smaller.'
  }
  if (files.reduce((total, { size }) => total + size, 0) > MAX_TOTAL_ATTACHMENT_BYTES) {
    return 'Files must total 50 MiB or less.'
  }
  return ''
}
