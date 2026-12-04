import { ChevronRight, Megaphone, MessagesSquare, NotebookText, Settings } from 'lucide-react'
import { Card, CardContent } from '../../../components/ui/card'

// Same icons as the sidebar, so each shortcut is recognisable.
const quickActions = [
  { label: 'Announcements', hint: 'Write and publish updates', href: '/super_admin/announcements', Icon: Megaphone },
  { label: 'Messages', hint: 'Read and send messages', href: '/super_admin/messages', Icon: MessagesSquare },
  { label: 'Settings', hint: 'Security and system options', href: '/super_admin/settings', Icon: Settings },
  { label: 'Activity log', hint: 'Review sign-ins and changes', href: '/super_admin/activity-log', Icon: NotebookText },
]

function PanelHeader({ id, title, description, action }) {
  return (
    <header className="dashboard-panel__header">
      <div>
        <h2 id={id}>{title}</h2>
        <p>{description}</p>
      </div>
      {action}
    </header>
  )
}

export function ActivityLogsPanel({ entries, icons, preview, emptyText }) {
  return (
    <Card className="activity-logs dashboard-panel">
      <section aria-labelledby="activity-logs-title">
        <PanelHeader
          id="activity-logs-title"
          title="Activity logs"
          description={preview ? 'Sample log entries.' : 'Sign-ins and settings changes.'}
          action={<a className="dashboard-panel__link" href="/super_admin/activity-log">View all</a>}
        />
        <CardContent className="dashboard-panel__content">
          {entries.length ? (
            <ol className="activity-feed">
              {entries.map((entry, index) => {
                const Icon = icons[entry.kind] ?? icons.default
                return (
                  <li className="activity-feed__item" key={`${entry.kind}-${index}`}>
                    <span className="activity-feed__icon" aria-hidden="true">
                      <Icon size={20} />
                    </span>
                    <div className="activity-feed__copy">
                      <strong>{entry.label}</strong>
                      <p>{entry.details}</p>
                    </div>
                    <span className="activity-feed__time">{entry.time}</span>
                  </li>
                )
              })}
            </ol>
          ) : (
            <p className="dashboard-panel__empty" role="status">{emptyText}</p>
          )}
        </CardContent>
      </section>
    </Card>
  )
}

export function SystemStatusPanel({ rows }) {
  return (
    <Card className="system-status dashboard-panel">
      <section aria-labelledby="system-status-title">
        <PanelHeader id="system-status-title" title="System status" description="What needs attention now." />
        <CardContent className="dashboard-panel__content">
          <dl className="dashboard-status">
            {rows.map(({ label, value, href }) => (
              <div key={label}>
                <dt>{href ? <a href={href}>{label}</a> : label}</dt>
                <dd>{value}</dd>
              </div>
            ))}
          </dl>
        </CardContent>
      </section>
    </Card>
  )
}

export function AnnouncementsPanel({ announcements, emptyText }) {
  return (
    <Card className="latest-announcements dashboard-panel">
      <section aria-labelledby="latest-announcements-title">
        <PanelHeader id="latest-announcements-title" title="Latest announcements" description="Last 3 published." />
        <CardContent className="dashboard-panel__content">
          {announcements.length ? (
            <ul className="dashboard-announcements">
              {announcements.map((item) => (
                <li key={item.id}>
                  <strong>{item.title}</strong>
                  <span>{item.time}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="dashboard-panel__empty" role="status">{emptyText}</p>
          )}
        </CardContent>
      </section>
    </Card>
  )
}

export function QuickActionsPanel() {
  return (
    <Card className="quick-actions dashboard-panel">
      <section aria-labelledby="quick-actions-title">
        <PanelHeader id="quick-actions-title" title="Quick actions" description="Go to a common task." />
        <CardContent className="dashboard-panel__content">
          <ul className="dashboard-actions">
            {quickActions.map(({ label, hint, href, Icon }) => (
              <li key={href}>
                <a href={href}>
                  <span className="dashboard-actions__icon" aria-hidden="true">
                    <Icon size={20} />
                  </span>
                  <span className="dashboard-actions__text">
                    <strong>{label}</strong>
                    <span>{hint}</span>
                  </span>
                  <ChevronRight className="dashboard-actions__chevron" aria-hidden="true" size={16} />
                </a>
              </li>
            ))}
          </ul>
        </CardContent>
      </section>
    </Card>
  )
}
