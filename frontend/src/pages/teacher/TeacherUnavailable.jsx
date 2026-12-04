import './TeacherUnavailable.css'

export default function TeacherUnavailable({ previewData, route }) {
  return (
    <section
      className="teacher-unavailable-page"
      aria-labelledby="teacher-unavailable-title"
    >
      <header className="page-header">
        <p className="portal-page-kicker">Teaching</p>
        <h1 id="teacher-unavailable-title">This page is unavailable</h1>
      </header>

      <div className="teacher-unavailable-message" role="alert">
        <p>
          {previewData?.message
            ?? route?.unavailableMessage
            ?? 'This page is unavailable right now.'}
        </p>
        <a className="button button--secondary" href="/teacherdashboard">
          Return to dashboard
        </a>
      </div>
    </section>
  )
}
