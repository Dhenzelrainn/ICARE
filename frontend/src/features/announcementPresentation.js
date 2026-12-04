const MANILA_TIME_ZONE = 'Asia/Manila'

const announcementTimestamp = new Intl.DateTimeFormat('en-PH', {
  dateStyle: 'medium',
  timeStyle: 'short',
  timeZone: MANILA_TIME_ZONE,
})

const manilaInputParts = new Intl.DateTimeFormat('en-CA', {
  timeZone: MANILA_TIME_ZONE,
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
  hourCycle: 'h23',
})

export function formatAnnouncementTimestamp(value) {
  if (!value) return ''
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return 'Date unavailable'
  return announcementTimestamp.format(date)
}

export function toManilaDateTimeLocal(value) {
  if (!value) return ''
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''

  const parts = Object.fromEntries(
    manilaInputParts
      .formatToParts(date)
      .filter(({ type }) => type !== 'literal')
      .map(({ type, value: part }) => [type, part]),
  )
  return `${parts.year}-${parts.month}-${parts.day}T${parts.hour}:${parts.minute}`
}

export function formatAttachmentSize(sizeBytes) {
  if (!Number.isSafeInteger(sizeBytes) || sizeBytes < 0) {
    return 'Size unavailable'
  }
  if (sizeBytes < 1024) return `${sizeBytes} bytes`

  const units = ['KiB', 'MiB', 'GiB']
  let value = sizeBytes
  let unit = units[0]
  for (const candidate of units) {
    value /= 1024
    unit = candidate
    if (value < 1024) break
  }

  const digits = Number.isInteger(value) ? 0 : 1
  return `${value.toFixed(digits)} ${unit}`
}
