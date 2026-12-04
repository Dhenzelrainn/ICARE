import { TeacherPreviewState } from '../../components/teacher/TeacherPreview.jsx'
import './TeacherStudents.css'

function formatCreatedAt(value) {
  if (!value) return 'Record date is not available.'

  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return 'Record date is not available.'

  return new Intl.DateTimeFormat('en', {
    day: '2-digit',
    month: 'long',
    timeZone: 'UTC',
    year: 'numeric',
  }).format(date)
}

export default function TeacherStudentDetail({ previewData }) {
  const student = previewData?.page === 'teacher-student-detail'
    ? previewData.student
    : null

  return (
    <section className="teacher-student-detail-page" aria-labelledby="teacher-student-detail-title">
      <header className="page-header teacher-student-detail-heading">
        <div>
          <p className="portal-page-kicker">Teaching</p>
          <h1 id="teacher-student-detail-title">Student details</h1>
        </div>
        <a className="button button--secondary" href="/teacher/students">
          Back to assigned students
        </a>
      </header>

      {previewData?.page !== 'teacher-student-detail' ? (
        <TeacherPreviewState title="Student details unavailable" role="alert">
          {previewData?.message
            ?? 'Student details are unavailable right now.'}
        </TeacherPreviewState>
      ) : previewData.state === 'error' ? (
        <TeacherPreviewState title="Student details unavailable" role="alert">
          {previewData.message ?? 'Student details are unavailable right now.'}
        </TeacherPreviewState>
      ) : previewData.state === 'not-found' || !student ? (
        <TeacherPreviewState title="Student record not found">
          This student record could not be found.
        </TeacherPreviewState>
      ) : (
        <section
          className="teacher-student-card surface"
          aria-labelledby="teacher-student-name"
        >
          <h2 id="teacher-student-name">
            {[student.first_name, student.last_name].filter(Boolean).join(' ')}
          </h2>
          <dl className="teacher-student-details">
            <dt>Record created</dt>
            <dd>{formatCreatedAt(student.created_at)}</dd>
          </dl>
        </section>
      )}
    </section>
  )
}
