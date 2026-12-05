import { TeacherPreviewState } from '../../components/teacher/TeacherPreview.jsx'
import './TeacherDashboard.css'

export default function TeacherDashboard({ previewData }) {
  if (
    previewData?.page !== 'teacher-dashboard'
    || previewData.state !== 'ready'
    || !Number.isInteger(previewData.totalStudents)
    || previewData.totalStudents < 0
  ) {
    return (
      <section className="teacher-dashboard-page staff-dashboard" aria-labelledby="teacher-dashboard-title">
        <header className="page-header portal-page-heading">
          <div>
            <p className="portal-page-kicker">Overview</p>
            <h1 id="teacher-dashboard-title">Teacher Dashboard</h1>
          </div>
        </header>
        <TeacherPreviewState title="Dashboard data is unavailable" role="alert">
          {previewData?.message
            ?? 'Teacher dashboard data is unavailable right now.'}
        </TeacherPreviewState>
      </section>
    )
  }

  const { totalStudents } = previewData

  return (
    <section className="teacher-dashboard-page staff-dashboard" aria-labelledby="teacher-dashboard-title">
      <header className="page-header portal-page-heading">
        <div>
          <p className="portal-page-kicker">Overview</p>
          <h1 id="teacher-dashboard-title">Teacher Dashboard</h1>
        </div>
      </header>

      <section
        className="teacher-dashboard-summary surface"
        aria-labelledby="teacher-dashboard-student-count"
      >
        <div>
          <h2 id="teacher-dashboard-student-count">Students assigned today</h2>
          <p className="teacher-dashboard-summary__count">{totalStudents}</p>
        </div>
        {totalStudents === 0 && (
          <p role="status">No students are assigned to you today.</p>
        )}
      </section>

      <div className="teacher-dashboard-information">
        <section className="teacher-dashboard-information__section surface">
          <h2>Learning scores</h2>
          <p role="status">
            Learning scores are unavailable in the approved data model.
          </p>
        </section>
        <section className="teacher-dashboard-information__section surface">
          <h2>Report history</h2>
          <p role="status">
            Report history is unavailable in the approved data model.
          </p>
        </section>
      </div>

      <section
        className="teacher-dashboard-actions"
        aria-labelledby="teacher-dashboard-actions-title"
      >
        <h2 id="teacher-dashboard-actions-title">Quick Actions</h2>
        <nav aria-label="Teacher dashboard actions">
          <a className="button button--primary" href="/teacher/attendance/calendar">
            Attendance
          </a>
          <a className="button button--secondary" href="/teacher/students">
            Students Management
          </a>
          <a className="button button--secondary" href="/teacher/reports">
            Reports
          </a>
          <a className="button button--secondary" href="/teacher_Progress">
            Students Progress
          </a>
        </nav>
      </section>
    </section>
  )
}
