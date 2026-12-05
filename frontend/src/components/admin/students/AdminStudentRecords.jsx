import { useRef } from 'react'
import { X } from 'lucide-react'
import {
  InputGroup,
  InputGroupAddon,
  InputGroupButton,
  InputGroupInput,
} from '../../ui/input-group.jsx'
import { StudentTabs } from './StudentTabs.jsx'
import {
  formatAdminStudentDate,
  getAdminStudentName,
} from '../../../features/admin/students/adminStudents.js'

export function StudentDirectoryView({
  state,
  records,
  search,
  searchInput,
  onSearchInput,
  onSearchSubmit,
  onSearchClear,
}) {
  const regionRef = useRef(null)
  const searchRef = useRef(null)

  function clearSearch() {
    onSearchClear()
    searchRef.current?.focus()
  }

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
    <section
      className="admin-students-page"
      aria-labelledby="admin-students-title"
    >
      <header className="page-header portal-page-heading admin-students-header">
        <h1 id="admin-students-title">Students</h1>
        <p>Find a student and open their read-only record.</p>
      </header>

      <StudentTabs active="records" />

      <section
        className="admin-students-search"
        aria-labelledby="admin-students-search-title"
      >
        <h2 id="admin-students-search-title">Search students</h2>
        <form role="search" onSubmit={onSearchSubmit}>
          <div className="admin-students-search__field">
            <label htmlFor="admin-students-search-input">Student name</label>
            <InputGroup className="admin-students-search__group">
              <InputGroupInput
                ref={searchRef}
                id="admin-students-search-input"
                type="search"
                value={searchInput ?? ''}
                onChange={(event) => onSearchInput(event.target.value)}
              />
              {searchInput && (
                <InputGroupAddon align="inline-end">
                  <InputGroupButton
                    className="admin-students-search__clear"
                    size="icon-sm"
                    aria-label="Clear search"
                    onClick={clearSearch}
                  >
                    <X aria-hidden="true" size={16} />
                  </InputGroupButton>
                </InputGroupAddon>
              )}
            </InputGroup>
          </div>
          <button className="btn btn-primary" type="submit">
            Search
          </button>
        </form>
      </section>

      {state === 'loading' && (
        <p className="role-page-loading" role="status" aria-busy="true">
          Loading student records.
        </p>
      )}

      {state === 'error' && (
        <section className="admin-students-empty" role="alert">
          <h2>Student list unavailable</h2>
          <p>Student records could not be loaded. Refresh the page to try again.</p>
        </section>
      )}

      {state === 'loaded' && records.length === 0 && (
        <section className="admin-students-empty" role="status">
          {search ? (
            <>
              <h2>No matching students</h2>
              <p>No student records match this search.</p>
              <a className="btn btn-outline-primary" href="/admin_students">
                Clear search
              </a>
            </>
          ) : (
            <>
              <h2>No student records</h2>
              <p>No student records are available for this daycare.</p>
            </>
          )}
        </section>
      )}

      {state === 'loaded' && records.length > 0 && (
        <>
          <p className="admin-students-scroll-hint">
            If the table extends beyond the available width, focus it and use
            the left and right arrow keys to scroll.
          </p>
          <div
            ref={regionRef}
            className="admin-students-table-region"
            role="region"
            tabIndex={0}
            aria-label="Student records table. Use the left and right arrow keys to scroll horizontally."
            onKeyDown={handleScrollKeys}
          >
            <table className="table align-middle admin-students-table">
              <caption className="visually-hidden">Student records</caption>
              <thead>
                <tr>
                  <th scope="col">Name</th>
                  <th scope="col">Student ID</th>
                  <th scope="col">Record added</th>
                  <th scope="col" className="text-end">Details</th>
                </tr>
              </thead>
              <tbody>
                {records.map((student) => (
                  <tr key={student.id}>
                    <td>{getAdminStudentName(student)}</td>
                    <td className="admin-students-id">{student.id}</td>
                    <td>{formatAdminStudentDate(student.created_at)}</td>
                    <td className="text-end">
                      <a
                        className="btn btn-outline-primary admin-students-details-link"
                        href={`/view_admin_student/${student.id}`}
                      >
                        View student
                      </a>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  )
}

export function StudentDetailView({ state, student }) {
  return (
    <section
      className="admin-students-page admin-student-detail-page"
      aria-labelledby="admin-student-detail-title"
    >
      <header className="page-header portal-page-heading admin-student-detail-header">
        <div>
          <h1 id="admin-student-detail-title">Student details</h1>
          <p>Read-only student record.</p>
        </div>
        <a className="btn btn-outline-primary" href="/admin_students">
          Back to students
        </a>
      </header>

      {state === 'loading' && (
        <p className="role-page-loading" role="status" aria-busy="true">
          Loading student details.
        </p>
      )}

      {state === 'notFound' && (
        <section className="admin-students-empty" role="status">
          <h2>Student not found</h2>
          <p>This student record is unavailable.</p>
        </section>
      )}

      {state === 'error' && (
        <section className="admin-students-empty" role="alert">
          <h2>Student details unavailable</h2>
          <p>Student details could not be loaded. Refresh the page to try again.</p>
        </section>
      )}

      {state === 'loaded' && student && (
        <section
          className="surface admin-student-detail-record"
          aria-labelledby="admin-student-record-title"
        >
          <h2 id="admin-student-record-title">Student record</h2>
          <dl>
            <div>
              <dt>Student ID</dt>
              <dd className="admin-students-id">{student.id}</dd>
            </div>
            <div>
              <dt>Name</dt>
              <dd>{getAdminStudentName(student)}</dd>
            </div>
            <div>
              <dt>Record added</dt>
              <dd>{formatAdminStudentDate(student.created_at, true)}</dd>
            </div>
          </dl>
        </section>
      )}
    </section>
  )
}
