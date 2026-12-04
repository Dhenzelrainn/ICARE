const pageSize = 100

export function paginateSuperAdminRecords(records, requestedPage) {
  const totalPages = Math.max(1, Math.ceil(records.length / pageSize))
  const page = Number.isSafeInteger(requestedPage) && requestedPage > 0
    ? Math.min(requestedPage, totalPages)
    : 1
  const start = (page - 1) * pageSize

  return {
    data: records.slice(start, start + pageSize),
    page,
    pageSize,
    total: records.length,
    hasPrevious: page > 1,
    hasNext: page < totalPages,
  }
}
