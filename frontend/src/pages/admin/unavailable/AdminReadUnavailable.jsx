import { StudentTabs } from '../../../components/admin/students/StudentTabs.jsx'
import '../../../components/admin/students/StudentTabs.css'

const studentViews = new Set([
  'studentAccounts',
  'archivedStudents',
  'graduatedStudents',
])

const unavailableMessages = {
  archivedStudents: 'Student archive status is not modeled in the approved schema.',
  graduatedStudents: 'Graduation status is not modeled in the approved schema.',
  addTeacher: 'Adding teachers is not available yet.',
  adminHome: 'This page has no content.',
  studentAccounts:
    'Student account lists are not available in the approved read scope.',
  enrollmentDetail:
    'Enrollment details are not part of the approved data model.',
  reports:
    'Report records and attachment access are not part of the approved read scope.',
}

export default function AdminReadUnavailable({ route }) {
  const message = unavailableMessages[route.view]
  if (!message) {
    throw new Error(`Unsupported unavailable Admin view: ${route.view}`)
  }

  if (studentViews.has(route.view)) {
    return (
      <section aria-labelledby="admin-read-unavailable-heading">
        <header className="page-header portal-page-heading">
          <h1 id="admin-read-unavailable-heading">Students</h1>
        </header>
        <StudentTabs active={route.view} />
        <p className="notice notice--error" role="alert">
          {message}
        </p>
      </section>
    )
  }

  return (
    <section aria-labelledby="admin-read-unavailable-heading">
      <header className="page-header portal-page-heading">
        <h1 id="admin-read-unavailable-heading">This page is unavailable</h1>
      </header>
      <p className="notice notice--error" role="alert">
        {message}
      </p>
      <a className="button button--primary" href="/admin_students">
        Return to students
      </a>
    </section>
  )
}
