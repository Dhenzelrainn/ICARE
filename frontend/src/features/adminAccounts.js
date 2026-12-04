const rowFields = ['id', 'username', 'role', 'status', 'created_at']
const envelopeFields = ['data', 'pagination', 'search']
const paginationFields = ['page', 'pageSize', 'hasPrevious', 'hasNext']
const pageSize = 100

function hasExactKeys(value, fields) {
  return (
    value !== null
    && typeof value === 'object'
    && !Array.isArray(value)
    && Object.keys(value).length === fields.length
    && fields.every((field) => Object.hasOwn(value, field))
  )
}

export function buildAdminAccountsUrl(search, page) {
  const parameters = new URLSearchParams()
  const trimmedSearch = search.trim()

  if (trimmedSearch) parameters.set('search', trimmedSearch)
  if (Number.isInteger(page) && page > 1) parameters.set('page', String(page))

  const query = parameters.toString()
  return `/api/superadmin/admins${query ? `?${query}` : ''}`
}

export async function loadAllAdminAccounts(search, requestPage) {
  const trimmedSearch = search.trim()
  const rows = []
  let page = 1

  while (true) {
    const payload = await requestPage(buildAdminAccountsUrl(trimmedSearch, page))
    if (
      !isAdminAccountsPayload(payload)
      || payload.pagination.page !== page
      || payload.search !== trimmedSearch
    ) {
      throw new Error('Admin accounts are unavailable.')
    }

    rows.push(...payload.data)
    if (!payload.pagination.hasNext) return rows
    if (!payload.data.length) {
      throw new Error('Admin accounts are unavailable.')
    }

    page += 1
  }
}

export function filterAdminAccounts(rows, status) {
  if (!['active', 'inactive'].includes(status)) return rows
  return rows.filter((row) => row.status === status)
}

export function paginateAdminAccounts(rows, requestedPage) {
  const totalPages = Math.max(1, Math.ceil(rows.length / pageSize))
  const page = Number.isSafeInteger(requestedPage) && requestedPage > 0
    ? Math.min(requestedPage, totalPages)
    : 1
  const start = (page - 1) * pageSize

  return {
    data: rows.slice(start, start + pageSize),
    page,
    pageSize,
    total: rows.length,
    hasPrevious: page > 1,
    hasNext: page < totalPages,
  }
}

export function isAdminAccountsPayload(payload) {
  if (
    !hasExactKeys(payload, envelopeFields)
    || !Array.isArray(payload.data)
    || payload.data.length > pageSize
    || typeof payload.search !== 'string'
    || !hasExactKeys(payload.pagination, paginationFields)
    || !Number.isInteger(payload.pagination.page)
    || payload.pagination.page < 1
    || payload.pagination.pageSize !== pageSize
    || typeof payload.pagination.hasPrevious !== 'boolean'
    || typeof payload.pagination.hasNext !== 'boolean'
  ) {
    return false
  }

  return payload.data.every((row) => (
    hasExactKeys(row, rowFields)
    && rowFields.every((field) => typeof row[field] === 'string')
    && row.role === 'Admin'
    && ['active', 'inactive'].includes(row.status)
  ))
}
