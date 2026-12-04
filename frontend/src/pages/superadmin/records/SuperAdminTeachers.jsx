import { useEffect, useMemo, useRef, useState } from 'react'
import { Avatar, AvatarFallback } from '../../../components/ui/avatar.jsx'
import { Badge } from '../../../components/ui/badge.jsx'
import { buttonVariants } from '../../../components/ui/button.jsx'
import { Card, CardContent, CardHeader } from '../../../components/ui/card.jsx'
import { SuperAdminSearchField } from '../../../components/superadmin/records/SuperAdminSearchField.jsx'
import {
  Table,
  TableBody,
  TableCaption,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '../../../components/ui/table.jsx'
import { SuperAdminRecordsFooter } from '../../../components/superadmin/records/SuperAdminRecordsFooter.jsx'
import { paginateSuperAdminRecords } from '../../../features/superadmin/records/superadminRecords.js'
import {
  filterTeachers,
  getTeacherName,
  loadSuperAdminTeacherRecord,
  loadSuperAdminTeacherRecords,
} from '../../../features/superadmin/records/superadminTeachers.js'
import { requestJson } from '../../../lib/api.js'

const EMPTY_TEACHERS = []

function readSearchParameter() {
  return new URLSearchParams(window.location.search).get('search') ?? ''
}

function readPageParameter() {
  const page = Number(new URLSearchParams(window.location.search).get('page'))
  return Number.isSafeInteger(page) && page > 0 ? page : 1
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
    <p className="alert alert-info superadmin-teachers-preview" role="note">
      Local preview data. These fixed sample records are not live system data.
    </p>
  )
}

function UnavailableState() {
  return (
    <div className="alert alert-warning superadmin-teachers-state" role="status">
      Teacher records are unavailable outside the local preview.
    </div>
  )
}

function EmptyState({ heading, message, children }) {
  return (
    <div className="superadmin-teachers-empty" role="status">
      <h2>{heading}</h2>
      <p>{message}</p>
      {children}
    </div>
  )
}

function TeacherToolbar({
  searchInput,
  onSearchChange,
  onClear,
  archived,
  live = false,
}) {
  return (
    <section
      className="admin-accounts-toolbar superadmin-records-toolbar"
      aria-labelledby="teacher-records-toolbar-title"
    >
      <h2 id="teacher-records-toolbar-title">
        {archived ? 'All archived teachers' : 'All teachers'}
      </h2>
      {(live || !archived) && (
        <form
          className="admin-accounts-toolbar__controls superadmin-records-toolbar__controls"
          role="search"
          onSubmit={(event) => event.preventDefault()}
        >
          <div className="superadmin-records-toolbar__field superadmin-records-toolbar__field--search">
            <label htmlFor="teacher-search">Search</label>
            <div className="admin-accounts-search-field">
              <SuperAdminSearchField
                id="teacher-search"
                placeholder={live
                  ? 'Username or teacher ID'
                  : 'Name, username, email, or mobile'}
                value={searchInput}
                onChange={onSearchChange}
                onClear={onClear}
              />
            </div>
          </div>
        </form>
      )}
    </section>
  )
}

function TeacherTable({ teachers, archived = false, live = false }) {
  const regionRef = useRef(null)
  const columns = live
    ? ['ID', 'Username', 'Status', 'Registered', 'Details']
    : archived
      ? ['ID', 'Name', 'Username', 'Email', 'Mobile', 'Date created', 'Details']
      : ['ID', 'Name', 'Username', 'Email', 'Mobile', 'Status', 'Registered', 'Details']

  function handleScrollKeys(event) {
    const region = regionRef.current
    if (!region) return

    if (event.key === 'Home') {
      region.scrollLeft = 0
    } else if (event.key === 'End') {
      region.scrollLeft = region.scrollWidth
    } else if (event.key === 'ArrowLeft') {
      region.scrollLeft -= 80
    } else if (event.key === 'ArrowRight') {
      region.scrollLeft += 80
    } else {
      return
    }
    event.preventDefault()
  }

  return (
    <>
      <p className="superadmin-teachers-scroll-hint">
        If the table extends beyond the available width, focus it and use the
        left and right arrow keys to scroll.
      </p>
      <Table
        textAlign="left"
        className={`admin-accounts-table superadmin-teachers-table${archived ? ' superadmin-teachers-table--archived' : ''}${live ? ' superadmin-teachers-table--live' : ''}`}
        containerProps={{
          ref: regionRef,
          className: 'admin-accounts-table-region superadmin-teachers-table-region',
          role: 'region',
          tabIndex: 0,
          'aria-label': `${archived ? 'Archived ' : ''}teacher records table. Use the left and right arrow keys to scroll horizontally.`,
          onKeyDown: handleScrollKeys,
        }}
      >
        <TableCaption className="visually-hidden">
          {archived ? 'Archived teacher records' : 'Teacher records'}
        </TableCaption>
        <TableHeader>
          <TableRow>
            {columns.map((column) => (
              <TableHead
                scope="col"
                textAlign={column === 'Details' ? 'right' : 'left'}
                density="compact"
                key={column}
              >
                {column}
              </TableHead>
            ))}
          </TableRow>
        </TableHeader>
        <TableBody>
          {teachers.map((teacher) => (
            <TableRow key={teacher.id}>
              <TableCell textAlign="left" density="compact">
                {teacher.id}
              </TableCell>
              {live ? (
                <>
                  <TableCell textAlign="left" density="compact">
                    {teacher.username}
                  </TableCell>
                  <TableCell textAlign="left" density="compact">
                    <Badge
                      className={`superadmin-status ${
                        teacher.status === 'active'
                          ? 'superadmin-status--success'
                          : 'superadmin-status--neutral'
                      }`}
                      variant="outline"
                    >
                      {teacher.status}
                    </Badge>
                  </TableCell>
                </>
              ) : (
                <>
                  <TableCell textAlign="left" density="compact">
                    {getTeacherName(teacher) || 'Not provided'}
                  </TableCell>
                  <TableCell textAlign="left" density="compact">
                    {teacher.username || 'Not provided'}
                  </TableCell>
                  <TableCell
                    className="superadmin-teachers-email"
                    textAlign="left"
                    density="compact"
                  >
                    {teacher.email || 'Not provided'}
                  </TableCell>
                  <TableCell textAlign="left" density="compact">
                    {teacher.mobile_number || 'Not provided'}
                  </TableCell>
                </>
              )}
              {!live && !archived && (
                <TableCell textAlign="left" density="compact">
                  <Badge
                    className={`superadmin-status ${
                      teacher.status === 'Active'
                        ? 'superadmin-status--success'
                        : 'superadmin-status--neutral'
                    }`}
                    variant="outline"
                  >
                    {teacher.status || 'Unknown'}
                  </Badge>
                </TableCell>
              )}
              <TableCell textAlign="left" density="compact">
                {live ? (
                  <time dateTime={teacher.created_at}>
                    {teacher.created_at.slice(0, 10)}
                  </time>
                ) : (
                  teacher.created_at || 'Not provided'
                )}
              </TableCell>
              <TableCell textAlign="right" density="compact">
                <a
                  className={buttonVariants({
                    variant: 'default',
                    size: 'sm',
                    className: 'superadmin-teachers-details-link min-h-11',
                  })}
                  href={`/superadmin/view_teacher/${teacher.id}`}
                >
                  View details
                </a>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </>
  )
}

function TeacherDetails({ teacher, live = false }) {
  const groups = live ? [] : [
    {
      id: 'personal',
      title: 'Personal details',
      fields: [
        ['First name', teacher.first_name],
        ['Middle name', teacher.middle_name],
        ['Surname', teacher.surname],
        ['Birthday', teacher.birth_date],
        ['Age', teacher.age],
        ['Gender', teacher.gender],
      ],
    },
    {
      id: 'contact',
      title: 'Contact details',
      fields: [
        ['Email', teacher.email],
        ['Username', teacher.username],
        ['Mobile number', teacher.mobile_number],
      ],
    },
    {
      id: 'address',
      title: 'Address',
      fields: [
        ['Barangay', teacher.barangay],
        ['Street', teacher.street_address],
      ],
    },
  ]
  const summaryFacts = [
    { label: 'Teacher ID', value: teacher.id },
    { label: 'Status', value: teacher.status, isStatus: true },
    { label: 'Registered', value: teacher.created_at },
  ].filter(({ value }) => value !== undefined && value !== null && value !== '')
  const identityName = live
    ? String(teacher.username ?? '')
    : getTeacherName(teacher)
  const teacherName = identityName || 'Teacher record'
  const initials = identityName
    .split(live ? /[._\s-]+/ : /\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join('') || 'T'

  return (
    <article
      className="superadmin-teachers-profile"
      aria-labelledby="teacher-profile-name"
    >
      <Card className="superadmin-teachers-profile__summary">
        <CardContent>
          <div className="superadmin-teachers-profile__identity">
            <Avatar aria-hidden="true" size="lg">
              <AvatarFallback>{initials}</AvatarFallback>
            </Avatar>
            <div className="superadmin-teachers-profile__identity-copy">
              <h2 id="teacher-profile-name">{teacherName}</h2>
              {live && (
                <p className="superadmin-teachers-profile__role">
                  {teacher.role}
                </p>
              )}
            </div>
          </div>
          <dl className="superadmin-teachers-profile__facts">
            {summaryFacts.map((fact) => (
              <div key={fact.label}>
                <dt>{fact.label}</dt>
                <dd>
                  {fact.isStatus ? (
                    <Badge
                      className={`superadmin-status ${
                        ['Active', 'active'].includes(fact.value)
                          ? 'superadmin-status--success'
                          : 'superadmin-status--neutral'
                      }`}
                      variant="outline"
                    >
                      {fact.value}
                    </Badge>
                  ) : fact.label === 'Registered' && live ? (
                    <time dateTime={fact.value}>
                      {fact.value.slice(0, 10)}
                    </time>
                  ) : (
                    fact.value
                  )}
                </dd>
              </div>
            ))}
          </dl>
        </CardContent>
      </Card>

      {!live && (
        <div className="superadmin-teachers-profile__details-grid">
          {groups.map((group) => (
            <Card
              className={`superadmin-teachers-profile__detail-card superadmin-teachers-profile__detail-card--${group.id}`}
              key={group.id}
            >
              <section
                className={`superadmin-teachers-profile__group superadmin-teachers-profile__group--${group.id}`}
                aria-labelledby={`teacher-${group.id}-title`}
              >
                <CardHeader>
                  <h3 id={`teacher-${group.id}-title`}>{group.title}</h3>
                </CardHeader>
                <CardContent>
                  <dl>
                    {group.fields.map(([label, value]) => (
                      <div key={label}>
                        <dt>{label}</dt>
                        <dd>{value ?? 'Not provided'}</dd>
                      </div>
                    ))}
                  </dl>
                </CardContent>
              </section>
            </Card>
          ))}
        </div>
      )}
    </article>
  )
}

function TeacherUnavailableState({ children }) {
  return (
    <div className="alert alert-warning superadmin-teachers-state" role="alert">
      {children}
    </div>
  )
}

function TeacherLoadingState({ details = false }) {
  return (
    <p className="role-page-loading" role="status" aria-live="polite">
      {details ? 'Loading teacher details.' : 'Loading teacher records.'}
    </p>
  )
}

export function SuperAdminTeacherLiveView({
  route,
  state,
  payload,
  errorStatus,
  searchInput,
  onSearchChange,
  onClear,
  getPageHref,
  onPageChange,
}) {
  if (route.view === 'detail') {
    if (state === 'loading') return <TeacherLoadingState details />
    if (state === 'error' && errorStatus === 404) {
      return (
        <EmptyState
          heading="Teacher record not found"
          message="No Teacher record matches this ID."
        />
      )
    }
    if (state === 'error') {
      return (
        <TeacherUnavailableState>
          Teacher details are unavailable.
        </TeacherUnavailableState>
      )
    }

    return <TeacherDetails teacher={payload.data} live />
  }

  const archived = route.view === 'archived'
  const teachers = state === 'success' ? payload.data : []
  const pageResult = state === 'success' ? payload.pagination : null
  const emptyState = searchInput.trim()
    ? {
      heading: 'No matching teachers',
      message: 'No Teacher records match this search.',
    }
    : archived
      ? {
        heading: 'No archived teachers found',
        message: 'There are no archived Teacher records to show.',
      }
      : {
        heading: 'No teachers found',
        message: 'There are no Teacher records to show.',
      }

  return (
    <>
      <TeacherToolbar
        searchInput={searchInput}
        onSearchChange={onSearchChange}
        onClear={onClear}
        archived={archived}
        live
      />
      <section
        className="admin-accounts-results superadmin-records-results"
        aria-label="Teacher results"
        aria-busy={state === 'loading'}
      >
        {state === 'loading' && <TeacherLoadingState />}
        {state === 'error' && (
          <TeacherUnavailableState>
            Teacher records are unavailable.
          </TeacherUnavailableState>
        )}
        {state === 'success' && teachers.length > 0 && (
          <TeacherTable teachers={teachers} archived={archived} live />
        )}
        {state === 'success' && teachers.length === 0 && (
          <EmptyState {...emptyState} />
        )}
      </section>
      {pageResult && (
        <SuperAdminRecordsFooter
          pageResult={pageResult}
          singularLabel="teacher"
          pluralLabel="teachers"
          ariaLabel="Teacher pages"
          getPageHref={getPageHref}
          onPageChange={onPageChange}
          showCount={false}
        />
      )}
    </>
  )
}

export default function SuperAdminTeachers({ previewData, route }) {
  const hasPreview = previewData?.page === 'superadmin-teachers'
  const activeTeachers = Array.isArray(previewData?.teachers)
    ? previewData.teachers
    : EMPTY_TEACHERS
  const archivedTeachers = Array.isArray(previewData?.archivedTeachers)
    ? previewData.archivedTeachers
    : EMPTY_TEACHERS
  const [searchInput, setSearchInput] = useState(readSearchParameter)
  const [requestedPage, setRequestedPage] = useState(readPageParameter)
  const visibleTeachers = useMemo(
    () => filterTeachers(activeTeachers, searchInput),
    [activeTeachers, searchInput],
  )
  const isArchived = route.view === 'archived'
  const isLiveRoute = !hasPreview && (
    route.view === 'active'
    || route.view === 'archived'
    || (route.view === 'detail' && typeof route.teacherId === 'string')
  )
  const liveRequestKey = route.view === 'detail'
    ? `detail:${route.teacherId}`
    : `${route.view}:${searchInput.trim()}:${requestedPage}`
  const [liveLoad, setLiveLoad] = useState({
    key: null,
    state: 'loading',
    payload: null,
  })
  const currentLiveLoad = liveLoad.key === liveRequestKey
    ? liveLoad
    : { state: 'loading', payload: null }
  const title = isArchived
    ? 'Archived teachers'
    : route.view === 'detail'
      ? 'Teacher information'
      : 'Teachers'
  const pageTeachers = isArchived ? archivedTeachers : visibleTeachers
  const pageResult = useMemo(
    () => paginateSuperAdminRecords(pageTeachers, requestedPage),
    [pageTeachers, requestedPage],
  )
  const detailTeacher = route.view === 'detail'
    ? [...activeTeachers, ...archivedTeachers].find(
      (teacher) => Number(teacher.id) === route.teacherId,
    )
    : null
  const teacherEmptyState = searchInput.trim()
    ? {
      heading: 'No matching teachers',
      message: 'No local teacher records match this search.',
    }
    : isArchived
      ? {
        heading: 'No archived teachers in this preview',
        message: 'The local preview does not include archived teacher records.',
      }
      : {
        heading: 'No teachers in this preview',
        message: 'The local preview does not include teacher records.',
      }

  useEffect(() => {
    function syncSearch() {
      setSearchInput(readSearchParameter())
      setRequestedPage(readPageParameter())
    }

    window.addEventListener('popstate', syncSearch)
    return () => window.removeEventListener('popstate', syncSearch)
  }, [])

  useEffect(() => {
    if (!isLiveRoute) return undefined

    const controller = new AbortController()
    const request = (url) => requestJson(url, { signal: controller.signal })
    const key = liveRequestKey
    const load = route.view === 'detail'
      ? loadSuperAdminTeacherRecord(route.teacherId, request)
      : loadSuperAdminTeacherRecords({
        view: route.view,
        search: searchInput,
        page: requestedPage,
      }, request)

    load.then((payload) => {
      if (controller.signal.aborted) return
      setLiveLoad({ key, state: 'success', payload })
    }).catch((error) => {
      if (controller.signal.aborted) return
      setLiveLoad({
        key,
        state: 'error',
        errorStatus: error?.status,
      })
    })

    return () => controller.abort()
  }, [
    isLiveRoute,
    liveRequestKey,
    requestedPage,
    route.teacherId,
    route.view,
    searchInput,
  ])

  function updateSearch(search) {
    setSearchInput(search)
    setRequestedPage(1)
    const url = new URL(window.location.href)
    const normalizedSearch = search.trim()
    if (normalizedSearch) {
      url.searchParams.set('search', normalizedSearch)
    } else {
      url.searchParams.delete('search')
    }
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

  function clearSearch() {
    updateSearch('')
  }

  return (
    <section className="superadmin-page superadmin-teachers-page" aria-labelledby="teachers-title">
      <header className="page-header superadmin-teachers-header">
        <Breadcrumb currentPage={title} />
        <div className="superadmin-teachers-header__main">
          <div>
            <h1 id="teachers-title">{title}</h1>
            <p>
              {route.view === 'detail'
                ? hasPreview
                  ? 'Read-only profile details for this teacher.'
                  : isLiveRoute
                    ? 'Read-only Teacher account details.'
                    : 'Teacher details are unavailable outside the local preview.'
                : hasPreview
                  ? 'Review teacher records in the local preview.'
                  : isLiveRoute
                    ? 'Review live Teacher records.'
                    : 'Teacher records are unavailable outside the local preview.'}
            </p>
          </div>
          {route.view === 'active' && (
            <a
              className={buttonVariants({
                 variant: 'default',
                 className: 'superadmin-records-header-link',
              })}
              href="/superadmin/archived_teachers"
            >
              Archived teachers
            </a>
          )}
          {route.view !== 'active' && (
            <a
              className={buttonVariants({
                 variant: 'default',
                 className: 'superadmin-records-header-link',
              })}
              href="/super_admin/teachers"
            >
              Back to teachers
            </a>
          )}
        </div>
      </header>

      {hasPreview && <PreviewNotice />}

      {!hasPreview && !isLiveRoute && <UnavailableState />}

      {isLiveRoute && (
        <SuperAdminTeacherLiveView
          route={route}
          state={currentLiveLoad.state}
          payload={currentLiveLoad.payload}
          errorStatus={currentLiveLoad.errorStatus}
          searchInput={searchInput}
          onSearchChange={updateSearch}
          onClear={clearSearch}
          getPageHref={getPageHref}
          onPageChange={handlePaginationClick}
        />
      )}

      {hasPreview && route.view !== 'detail' && (
        <>
          <TeacherToolbar
            searchInput={searchInput}
            onSearchChange={updateSearch}
            onClear={clearSearch}
            archived={isArchived}
          />
          <section
            className="admin-accounts-results superadmin-records-results"
            aria-label="Teacher results"
          >
            {pageResult.data.length ? (
              <TeacherTable teachers={pageResult.data} archived={isArchived} />
            ) : (
              <EmptyState {...teacherEmptyState} />
            )}
          </section>
          <SuperAdminRecordsFooter
            pageResult={pageResult}
            singularLabel="teacher"
            pluralLabel="teachers"
            ariaLabel="Teacher pages"
            getPageHref={getPageHref}
            onPageChange={handlePaginationClick}
          />
        </>
      )}

      {hasPreview && route.view === 'detail' && (
        detailTeacher ? (
          <TeacherDetails teacher={detailTeacher} />
        ) : (
          <EmptyState
            heading="Teacher not included in this preview"
            message="This local preview has no record for the selected teacher."
          />
        )
      )}
    </section>
  )
}
