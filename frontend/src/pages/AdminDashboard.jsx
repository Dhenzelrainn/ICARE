import { UserRound } from 'lucide-react'

export default function AdminDashboard() {
  return (
    <section aria-labelledby="admin-dashboard-title">
      <header className="page-header portal-page-heading admin-dashboard-heading">
        <div className="admin-dashboard-heading__copy">
          <p className="portal-page-kicker">Overview</p>
          <h1 id="admin-dashboard-title">Admin Dashboard</h1>
        </div>
        <a
          className="admin-dashboard-account"
          href="/admin/profile"
          aria-label="View Admin profile"
          title="View Admin profile"
        >
          <span className="admin-dashboard-account__avatar" aria-hidden="true">
            <UserRound size={20} />
          </span>
          <span className="admin-dashboard-account__label">My profile</span>
        </a>
      </header>

      <section
        className="empty-state surface"
        role="status"
        aria-labelledby="admin-dashboard-unavailable-title"
      >
        <h2 id="admin-dashboard-unavailable-title">
          Dashboard counts are unavailable
        </h2>
        <p>The approved Admin data does not include dashboard totals.</p>
      </section>
    </section>
  )
}
