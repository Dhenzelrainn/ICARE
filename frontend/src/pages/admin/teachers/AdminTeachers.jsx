import { useEffect, useMemo, useRef, useState } from 'react'
import {
  buildAdminTeachersSearchUrl,
  filterAdminTeachers,
  getAdminTeacherName,
} from '../../../features/admin/teachers/adminTeachers.js'
import { Badge } from '../../../components/ui/badge.jsx'
import './AdminTeachers.css'

const PAGE_COPY = {
  active: {
    title: 'Teachers',
    unavailableTitle: 'Teacher records are unavailable',
    unavailableMessage:
      'Teacher records are unavailable outside the local preview.',
  },
  archived: {
    title: 'Archived Teachers',
    unavailableTitle: 'Archived teacher records are unavailable',
    unavailableMessage:
      'Archived teacher records are unavailable outside the local preview.',
  },
  detail: {
    title: 'Teacher Profile',
    unavailableTitle: 'Teacher details are unavailable',
    unavailableMessage:
      'Teacher details are unavailable outside the local preview.',
  },
}

const EMPTY_TEACHERS = []

function getTeacherName(teacher) {
  return getAdminTeacherName(teacher) || 'Not provided'
}

function getTeacherFullName(teacher) {
  const name = [teacher.first_name, teacher.middle_name, teacher.surname]
    .filter(Boolean)
    .join(' ')
  return name || 'Not provided'
}

function formatBirthday(value) {
  if (!value) return 'Not provided'

  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value

  return new Intl.DateTimeFormat('en-US', {
    month: 'long',
    day: '2-digit',
    year: 'numeric',
    timeZone: 'UTC',
  }).format(date)
}

function readSearchParameter() {
  return new URLSearchParams(window.location.search).get('search')?.trim() ?? ''
}

function PreviewNotice() {
  return (
    <p className="admin-teachers-preview" role="note">
      Local preview data. These fixed sample records are not live system data.
    </p>
  )
}

function UnavailableState({ page }) {
  return (
    <section
      className="admin-teachers-empty surface"
      role="status"
      aria-labelledby="admin-teachers-unavailable-title"
    >
      <h2 id="admin-teachers-unavailable-title">{page.unavailableTitle}</h2>
      <p>{page.unavailableMessage}</p>
    </section>
  )
}

function EmptyState({
  archived,
  searching,
  heading: customHeading,
  message: customMessage,
}) {
  const heading = customHeading ?? (archived
    ? 'No archived teachers in this preview'
    : searching
      ? 'No matching teachers'
      : 'No teachers in this preview')
  const message = customMessage ?? (archived
    ? 'The local preview does not include archived teacher records.'
    : searching
      ? 'No local teacher records match this name.'
      : 'The local preview does not include teacher records.')

  return (
    <section
      className="admin-teachers-empty surface"
      role="status"
      aria-labelledby="admin-teachers-empty-title"
    >
      <h2 id="admin-teachers-empty-title">{heading}</h2>
      <p>{message}</p>
    </section>
  )
}

function TeacherSearch({
  searchInput,
  onSearchInput,
  onSearchSubmit,
  onClearSearch,
  showClear,
}) {
  return (
    <section
      className="admin-teachers-search"
      aria-labelledby="admin-teacher-search-title"
    >
      <h2 id="admin-teacher-search-title">
        <label htmlFor="admin-teacher-search">Search teachers</label>
      </h2>
      <form role="search" onSubmit={onSearchSubmit}>
        <div className="admin-teachers-search__field">
          <input
            id="admin-teacher-search"
            className="form-control"
            type="search"
            name="search"
            autoComplete="off"
            placeholder="Teacher name"
            value={searchInput}
            onChange={(event) => onSearchInput(event.target.value)}
          />
        </div>
        <button className="btn btn-primary" type="submit">Search</button>
        {showClear && (
          <button
            className="btn btn-outline-secondary"
            type="button"
            onClick={onClearSearch}
          >
            Clear search
          </button>
        )}
      </form>
    </section>
  )
}

function TeacherTable({ teachers, archived }) {
  const regionRef = useRef(null)
  const columns = archived
    ? ['ID', 'Teacher name', 'Position']
    : ['ID', 'Teacher name', 'Position', 'Status', 'Details']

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
      <p className="admin-teachers-scroll-hint">
        If the table extends beyond the available width, focus it and use the
        left and right arrow keys to scroll.
      </p>
      <div
        ref={regionRef}
        className={`admin-teachers-table-region${archived ? ' admin-teachers-table-region--archived' : ''}`}
        role="region"
        tabIndex={0}
        aria-label={`${archived ? 'Archived ' : ''}Teacher records table. Use the left and right arrow keys to scroll horizontally.`}
        onKeyDown={handleScrollKeys}
      >
        <table className="admin-teachers-table">
          <caption className="visually-hidden">
            {archived ? 'Archived teacher records' : 'Teacher records'}
          </caption>
          <thead>
            <tr>
              {columns.map((column) => (
                <th
                  scope="col"
                  className={column === 'Details' ? 'text-end' : undefined}
                  key={column}
                >
                  {column}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {teachers.map((teacher) => (
              <tr key={teacher.id}>
                <td>{teacher.id}</td>
                <td>{getTeacherName(teacher)}</td>
                <td>{teacher.position || 'Not provided'}</td>
                {!archived && (
                  <>
                    <td className="text-end">
                      <Badge
                        variant="outline"
                        className={`admin-teachers-status${teacher.status === 'Active' ? ' admin-teachers-status--active' : ''}`}
                      >
                        {teacher.status || 'Unknown'}
                      </Badge>
                    </td>
                    <td>
                      <a
                        className="btn btn-outline-primary admin-teachers-detail-link"
                        href={`/view_teacher/${teacher.id}`}
                        aria-label={`View ${getTeacherName(teacher)} profile`}
                      >
                        View profile
                      </a>
                    </td>
                  </>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  )
}

function TeacherDetails({ teacher }) {
  const groups = [
    {
      title: 'Personal details',
      fields: [
        ['Age', teacher.age],
        ['Birthday', formatBirthday(teacher.birth_date)],
        ['Gender', teacher.gender],
      ],
    },
    {
      title: 'Contact details',
      fields: [
        ['Mobile', teacher.mobile_number],
        ['Email', teacher.email],
      ],
    },
    {
      title: 'Address',
      fields: [
        ['Barangay', teacher.barangay],
        ['Street', teacher.street_address],
      ],
    },
  ]

  return (
    <section
      className="admin-teachers-profile surface"
      aria-labelledby="admin-teachers-profile-name"
    >
      <header className="admin-teachers-profile__summary">
        <div>
          <h2 id="admin-teachers-profile-name">{getTeacherFullName(teacher)}</h2>
        </div>
        <dl className="admin-teachers-profile__facts">
          <div>
            <dt>Position</dt>
            <dd>{teacher.position || 'Not provided'}</dd>
          </div>
          <div>
            <dt>Status</dt>
            <dd>
              <Badge
                variant="outline"
                className={`admin-teachers-status${teacher.status === 'Active' ? ' admin-teachers-status--active' : ''}`}
              >
                {teacher.status || 'Unknown'}
              </Badge>
            </dd>
          </div>
          <div>
            <dt>Username</dt>
            <dd>{teacher.username || 'Not provided'}</dd>
          </div>
        </dl>
      </header>
      <div className="admin-teachers-profile__groups">
        {groups.map((group) => (
          <section
            className="admin-teachers-profile__group"
            aria-labelledby={`admin-teachers-${group.title.toLowerCase().replaceAll(' ', '-')}`}
            key={group.title}
          >
            <h3 id={`admin-teachers-${group.title.toLowerCase().replaceAll(' ', '-')}`}>
              {group.title}
            </h3>
            <dl>
              {group.fields.map(([label, value]) => (
                <div key={label}>
                  <dt>{label}</dt>
                  <dd>{value ?? 'Not provided'}</dd>
                </div>
              ))}
            </dl>
          </section>
        ))}
      </div>
    </section>
  )
}

export default function AdminTeachers({ previewData, route }) {
  const archived = route.view === 'archived'
  const activeList = route.view === 'active'
  const page = PAGE_COPY[route.view] ?? PAGE_COPY.active
  const hasPreview = previewData?.page === 'admin-teachers'
  const [searchInput, setSearchInput] = useState(readSearchParameter)
  const [appliedSearch, setAppliedSearch] = useState(readSearchParameter)
  const previewTeachers = archived
    ? previewData?.archivedTeachers
    : previewData?.teachers
  const teachers = hasPreview && Array.isArray(previewTeachers)
    ? previewTeachers
    : EMPTY_TEACHERS
  const detailView = route.view === 'detail'
  const teacherDetail = hasPreview ? previewData.teacherDetail : null
  const detailTeacher = detailView
    && Number(teacherDetail?.id) === route.teacherId
    ? teacherDetail
    : null
  const visibleTeachers = useMemo(
    () => activeList
      ? filterAdminTeachers(teachers, appliedSearch)
      : teachers,
    [activeList, appliedSearch, teachers],
  )

  useEffect(() => {
    function syncSearch() {
      const search = readSearchParameter()
      setSearchInput(search)
      setAppliedSearch(search)
    }

    window.addEventListener('popstate', syncSearch)
    return () => window.removeEventListener('popstate', syncSearch)
  }, [])

  function applySearch(event) {
    event.preventDefault()
    const search = searchInput.trim()
    const currentUrl = new URL(window.location.href)
    setSearchInput(search)

    const urlHasCanonicalSearch = search
      ? currentUrl.searchParams.get('search') === search
      : !currentUrl.searchParams.has('search')

    if (!urlHasCanonicalSearch) {
      window.history.pushState(
        null,
        '',
        buildAdminTeachersSearchUrl(currentUrl.href, search),
      )
    }
    setAppliedSearch(search)
  }

  function clearSearch() {
    if (appliedSearch) {
      window.history.pushState(
        null,
        '',
        buildAdminTeachersSearchUrl(window.location.href, ''),
      )
    }
    setSearchInput('')
    setAppliedSearch('')
  }

  return (
    <section
      className="admin-teachers-page"
      aria-labelledby="admin-teachers-title"
    >
      <header className="page-header portal-page-heading admin-teachers-header">
        <div>
          <p className="portal-page-kicker">Records</p>
          <h1 id="admin-teachers-title">{page.title}</h1>
        </div>
        <a
          className="btn btn-outline-primary admin-teachers-nav-link"
          href={activeList ? '/admin/archived_teachers' : '/admin_teachers'}
        >
          {activeList ? 'Archived teachers' : 'Back to teachers'}
        </a>
      </header>

      {hasPreview && <PreviewNotice />}

      {hasPreview && activeList && (
        <TeacherSearch
          searchInput={searchInput}
          onSearchInput={setSearchInput}
          onSearchSubmit={applySearch}
          onClearSearch={clearSearch}
          showClear={Boolean(searchInput || appliedSearch)}
        />
      )}

      {!hasPreview ? (
        <UnavailableState page={page} />
      ) : detailView ? (
        detailTeacher ? (
          <TeacherDetails teacher={detailTeacher} />
        ) : (
          <EmptyState
            archived={false}
            searching={false}
            heading="Teacher not included in this preview"
            message="This local preview has no record for the selected teacher."
          />
        )
      ) : visibleTeachers.length ? (
        <TeacherTable teachers={visibleTeachers} archived={archived} />
      ) : (
        <EmptyState
          archived={archived}
          searching={activeList && Boolean(appliedSearch)}
        />
      )}
    </section>
  )
}
