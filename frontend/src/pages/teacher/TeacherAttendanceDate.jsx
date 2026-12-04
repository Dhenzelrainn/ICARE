import { TeacherPreviewState } from '../../components/teacher/TeacherPreview.jsx'
import './TeacherAttendance.css'

function studentName(student) {
  return [student.first_name, student.last_name].filter(Boolean).join(' ')
}

function formatDate(value) {
  const date = new Date(`${value}T00:00:00Z`)
  if (Number.isNaN(date.getTime())) return 'Attendance record'

  return new Intl.DateTimeFormat('en', {
    day: '2-digit',
    month: 'long',
    timeZone: 'UTC',
    year: 'numeric',
  }).format(date)
}

export default function TeacherAttendanceDate({ previewData }) {
  const hasPreview = previewData?.page === 'teacher-attendance-date'
  const heading = hasPreview
    ? `Attendance for ${formatDate(previewData.date)}`
    : 'Attendance record'

  const students = Array.isArray(previewData?.students)
    ? previewData.students
    : []
  const savedAttendance = Array.isArray(previewData?.savedAttendance)
    ? previewData.savedAttendance
    : []

  return (
    <section
      className="teacher-attendance-date-page"
      aria-labelledby="teacher-attendance-date-title"
    >
      <header className="page-header teacher-attendance-date-heading">
        <div>
          <p className="portal-page-kicker">Teaching</p>
          <h1 id="teacher-attendance-date-title">{heading}</h1>
        </div>
        <a
          className="button button--secondary"
          href="/teacher/attendance/calendar"
        >
          Back to calendar
        </a>
      </header>

      {!hasPreview ? (
        <TeacherPreviewState title="Attendance record unavailable" role="alert">
          {previewData?.message
            ?? 'Attendance records are unavailable right now.'}
        </TeacherPreviewState>
      ) : previewData.state === 'error' ? (
        <TeacherPreviewState
          title="Attendance record unavailable"
          role="alert"
        >
          {previewData.message
            ?? 'Attendance records are unavailable right now.'}
        </TeacherPreviewState>
      ) : (
        <>
          {students.length > 0 ? (
            <section aria-labelledby="teacher-assigned-attendance-title">
              <h2 id="teacher-assigned-attendance-title">
                Assigned students
              </h2>
              <div
                className="teacher-attendance-table-region"
                role="region"
                aria-label="Attendance status by student"
                tabIndex="0"
              >
                <table className="teacher-attendance-table teacher-attendance-table--assigned">
                  <thead>
                    <tr>
                      <th scope="col">Student</th>
                      <th scope="col">Attendance status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {students.map((student) => (
                      <tr key={student.id}>
                        <th scope="row">{studentName(student)}</th>
                        <td>{student.attendance_status}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          ) : (
            <p className="teacher-attendance-empty" role="status">
              No students are assigned for this date.
            </p>
          )}

          {savedAttendance.length > 0 ? (
            <section
              className="teacher-saved-attendance"
              aria-labelledby="teacher-saved-attendance-title"
            >
              <h2 id="teacher-saved-attendance-title">Saved attendance</h2>
              <div
                className="teacher-attendance-table-region"
                role="region"
                aria-label="Saved attendance records"
                tabIndex="0"
              >
                <table className="teacher-attendance-table teacher-attendance-table--saved">
                  <thead>
                    <tr>
                      <th scope="col">Student</th>
                      <th scope="col">Status</th>
                      <th scope="col">Recorded at</th>
                    </tr>
                  </thead>
                  <tbody>
                    {savedAttendance.map((record) => (
                      <tr
                        key={`${record.student.first_name}-${record.recorded_at}`}
                      >
                        <th scope="row">{studentName(record.student)}</th>
                        <td>{record.status}</td>
                        <td>
                          <time dateTime={record.recorded_at}>
                            {record.recorded_at}
                          </time>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          ) : students.length > 0 ? (
            <p className="teacher-attendance-empty" role="status">
              No attendance records are available for this date.
            </p>
          ) : null}
        </>
      )}
    </section>
  )
}
