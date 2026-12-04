export default function AdminActivities() {
  return (
    <section aria-labelledby="admin-activities-title">
      <header className="page-header portal-page-heading">
        <p className="portal-page-kicker">Activity log</p>
        <h1 id="admin-activities-title">Recent activity</h1>
        <p>Review recorded activity for your daycare.</p>
      </header>

      <section
        className="empty-state surface"
        role="status"
        aria-labelledby="admin-activities-empty-title"
      >
        <h2 id="admin-activities-empty-title">
          Activity history is not available yet
        </h2>
        <p>No activity records are available to display in this view.</p>
      </section>
    </section>
  )
}
