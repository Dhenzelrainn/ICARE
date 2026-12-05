import './TeacherUnavailable.css'

export default function TeacherEnrollment() {
  return (
    <section className="teacher-unavailable-page" aria-labelledby="teacher-enrollment-title">
      <header className="page-header">
        <p className="portal-page-kicker">Teaching</p>
        <h1 id="teacher-enrollment-title">Enrollment</h1>
      </header>

      <div className="teacher-unavailable-message">
        <p>
          Help a guardian who is with you fill in the enrollment form. The Admin reviews and
          decides every application.
        </p>
        <a className="button button--primary" href="/enroll/assisted">Assist Enrollment</a>
        <a className="button button--secondary" href="/enroll/assisted/follow-up">
          Send Missing Documents
        </a>
      </div>
    </section>
  )
}
