import {
  Pagination,
  PaginationContent,
  PaginationItem,
  PaginationNext,
  PaginationPrevious,
} from '../../ui/pagination.jsx'

export function SuperAdminRecordsFooter({
  pageResult,
  singularLabel,
  pluralLabel,
  ariaLabel,
  getPageHref,
  onPageChange,
  showCount = true,
}) {
  // A single page needs no pager.
  const paged = pageResult.hasPrevious || pageResult.hasNext
  if (!paged && !showCount) return null

  const footerClassName = showCount
    ? 'admin-accounts-footer superadmin-records-footer'
    : 'admin-accounts-footer superadmin-records-footer superadmin-records-footer--pagination-only'

  return (
    <div className={footerClassName}>
      {showCount && (
        <p className="admin-accounts-count">
          {pageResult.total}{' '}
          {pageResult.total === 1 ? singularLabel : pluralLabel}
        </p>
      )}
      {paged && (
        <Pagination
          className="admin-accounts-pagination"
          aria-label={ariaLabel}
        >
          <PaginationContent className="admin-accounts-pagination__content">
            <PaginationItem>
              <PaginationPrevious
                text="Previous page"
                href={getPageHref(pageResult.page - 1)}
                isDisabled={!pageResult.hasPrevious}
                onClick={(event) => onPageChange(event, pageResult.page - 1)}
              />
            </PaginationItem>
            <PaginationItem>
              <span
                className="admin-accounts-pagination__current"
                aria-current="page"
              >
                Page {pageResult.page}
              </span>
            </PaginationItem>
            <PaginationItem>
              <PaginationNext
                text="Next page"
                href={getPageHref(pageResult.page + 1)}
                isDisabled={!pageResult.hasNext}
                onClick={(event) => onPageChange(event, pageResult.page + 1)}
              />
            </PaginationItem>
          </PaginationContent>
        </Pagination>
      )}
    </div>
  )
}
