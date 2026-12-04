import { useEffect, useMemo, useState } from 'react'
import {
  filterStudents,
  getStudentYear,
} from '../../../features/superadmin/records/superadminStudents.js'
import { buttonVariants } from '../../../components/ui/button.jsx'
import {
  StudentDetails,
  StudentTable,
} from '../../../components/superadmin/records/SuperAdminStudentRecords.jsx'
import { SuperAdminRecordsFooter } from '../../../components/superadmin/records/SuperAdminRecordsFooter.jsx'
import { StudentFilters } from '../../../components/superadmin/records/SuperAdminStudentFilters.jsx'
import { paginateSuperAdminRecords } from '../../../features/superadmin/records/superadminRecords.js'

const EMPTY_STUDENTS = []

function readFilterParameter(name) {
  return new URLSearchParams(window.location.search).get(name) ?? ''
}

function readSearchParameter() {
  return readFilterParameter('search').trim()
}

function readPageParameter() {
  const page = Number(readFilterParameter('page'))
  return Number.isSafeInteger(page) && page > 0 ? page : 1
}

const PAGE_TITLES = {
  active: 'Students',
  archived: 'Archived students',
  detail: 'Student information',
}

const PAGE_DESCRIPTIONS = {
  active: {
    preview: 'Review student records in the local preview.',
    unavailable: 'Student records are unavailable outside the local preview.',
  },
  archived: {
    preview: 'Review archived student records in the local preview.',
    unavailable: 'Archived student records are unavailable outside the local preview.',
  },
  detail: {
    preview: 'Read-only profile details for this student.',
    unavailable: 'Student details are unavailable outside the local preview.',
  },
}

function getEmptyState(hasFilters, isArchived) {
  if (hasFilters) {
    return {
      heading: 'No matching students',
      message: 'No local student records match the current filters.',
    }
  }
  if (isArchived) {
    return {
      heading: 'No archived students in this preview',
      message: 'The local preview does not include archived student records.',
    }
  }
  return {
    heading: 'No students in this preview',
    message: 'The local preview does not include student records.',
  }
}

function Breadcrumb({ currentPage }) {
  return (
    <nav className="dashboard-breadcrumb" aria-label="Breadcrumb">
      <ol>
        <li><span>Super Admin</span></li>
        <li aria-current="page"><span>{currentPage}</span></li>
      </ol>
    </nav>
  )
}

function PreviewNotice() {
  return (
    <p className="alert alert-info superadmin-students-preview" role="note">
      Local preview data. These fixed sample records are not live system data.
    </p>
  )
}

function EmptyState({ heading, message }) {
  return (
    <div className="superadmin-students-empty" role="status">
      <h2>{heading}</h2>
      <p>{message}</p>
    </div>
  )
}

export default function SuperAdminStudents({ previewData, route }) {
  const hasPreview = previewData?.page === 'superadmin-students'
  const activeStudents = Array.isArray(previewData?.students)
    ? previewData.students
    : EMPTY_STUDENTS
  const archivedStudents = Array.isArray(previewData?.archivedStudents)
    ? previewData.archivedStudents
    : EMPTY_STUDENTS
  const [searchInput, setSearchInput] = useState(readSearchParameter)
  const [yearInput, setYearInput] = useState(() => readFilterParameter('year'))
  const [requestedPage, setRequestedPage] = useState(readPageParameter)
  const isArchived = route.view === 'archived'
  const title = PAGE_TITLES[route.view]
  const description = PAGE_DESCRIPTIONS[route.view][
    hasPreview ? 'preview' : 'unavailable'
  ]
  const hasFilters = Boolean(searchInput.trim() || yearInput)
  const listedStudents = isArchived ? archivedStudents : activeStudents
  const visibleStudents = useMemo(
    () => filterStudents(listedStudents, searchInput, yearInput),
    [listedStudents, searchInput, yearInput],
  )
  const pageResult = useMemo(
    () => paginateSuperAdminRecords(visibleStudents, requestedPage),
    [visibleStudents, requestedPage],
  )
  const detailStudent = route.view === 'detail'
    ? [...activeStudents, ...archivedStudents].find(
      (student) => Number(student.id) === route.studentId,
    )
    : null
  const availableYears = [...new Set(listedStudents
    .map(getStudentYear)
    .filter(Boolean))]
    .sort((first, second) => second.localeCompare(first))

  useEffect(() => {
    function syncFilters() {
      const search = readSearchParameter()
      const year = readFilterParameter('year')
      setSearchInput(search)
      setYearInput(year)
      setRequestedPage(readPageParameter())
    }

    window.addEventListener('popstate', syncFilters)
    return () => window.removeEventListener('popstate', syncFilters)
  }, [])

  function updateFilters(search, year) {
    setSearchInput(search)
    setYearInput(year)
    setRequestedPage(1)
    const url = new URL(window.location.href)
    const normalizedSearch = search.trim()

    if (normalizedSearch) url.searchParams.set('search', normalizedSearch)
    else url.searchParams.delete('search')
    if (year) url.searchParams.set('year', year)
    else url.searchParams.delete('year')
    url.searchParams.delete('page')

    window.history.replaceState(null, '', `${url.pathname}${url.search}${url.hash}`)
  }

  function getPageHref(page) {
    const url = new URL(window.location.href)
    if (page > 1) url.searchParams.set('page', String(page))
    else url.searchParams.delete('page')
    return `${url.pathname}${url.search}`
  }

  function goToPage(page) {
    const url = new URL(window.location.href)
    if (page > 1) url.searchParams.set('page', String(page))
    else url.searchParams.delete('page')
    window.history.pushState(null, '', `${url.pathname}${url.search}${url.hash}`)
    setRequestedPage(page)
  }

  function handlePaginationClick(event, page) {
    if (
      event.button !== 0
      || event.metaKey
      || event.ctrlKey
      || event.shiftKey
      || event.altKey
    ) {
      return
    }

    event.preventDefault()
    goToPage(page)
  }

  function handleSearchChange(search) {
    updateFilters(search, yearInput)
  }

  function handleYearChange(year) {
    updateFilters(searchInput, year)
  }

  return (
    <section
      className="superadmin-page superadmin-students-page"
      aria-labelledby="students-title"
    >
      <header className="page-header superadmin-students-header">
        <Breadcrumb currentPage={title} />
        <div className="superadmin-students-header__main">
          <div>
            <h1 id="students-title">{title}</h1>
            <p>{description}</p>
          </div>
          {route.view === 'active' ? (
            <a
              className={buttonVariants({
                 variant: 'default',
                 className: 'superadmin-records-header-link',
              })}
              href="/superadmin/students/archived"
            >
              Archived students
            </a>
          ) : (
            <a
              className={buttonVariants({
                 variant: 'default',
                 className: 'superadmin-records-header-link',
              })}
              href="/super_admin/students"
            >
              Back to students
            </a>
          )}
        </div>
      </header>

      {hasPreview && <PreviewNotice />}

      {!hasPreview && (
        <div className="alert alert-warning superadmin-students-state" role="status">
          Student records are unavailable outside the local preview.
        </div>
      )}

      {hasPreview && route.view !== 'detail' && (
        <>
          <StudentFilters
            searchInput={searchInput}
            onSearchChange={handleSearchChange}
            yearInput={yearInput}
            onYearChange={handleYearChange}
            availableYears={availableYears}
            archived={isArchived}
          />

          <section
            className="admin-accounts-results superadmin-records-results"
            aria-label="Student results"
          >
            {pageResult.data.length ? (
              <StudentTable students={pageResult.data} archived={isArchived} />
            ) : (
              <EmptyState {...getEmptyState(hasFilters, isArchived)} />
            )}
          </section>
          <SuperAdminRecordsFooter
            pageResult={pageResult}
            singularLabel="student"
            pluralLabel="students"
            ariaLabel="Student pages"
            getPageHref={getPageHref}
            onPageChange={handlePaginationClick}
          />
        </>
      )}

      {hasPreview && route.view === 'detail' && (
        detailStudent ? (
          <StudentDetails student={detailStudent} />
        ) : (
          <EmptyState
            heading="Student not included in this preview"
            message="This local preview has no record for the selected student."
          />
        )
      )}
    </section>
  )
}
