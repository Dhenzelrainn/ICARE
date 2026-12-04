import { Card, CardContent } from '../../ui/card.jsx'

export function SettingsSectionLayout({ id, title, description, children }) {
  const titleId = `settings-group-${id}-title`

  return (
    <section
      className="settings-section-layout"
      aria-labelledby={titleId}
    >
      <header className="settings-section-layout__intro">
        <h3 id={titleId}>{title}</h3>
        <p>{description}</p>
      </header>
      <Card className="settings-section-card w-full gap-0 border-[var(--color-border)] bg-[var(--color-canvas)] py-0 shadow-none">
        <CardContent className="settings-section-card__content">
          {children}
        </CardContent>
      </Card>
    </section>
  )
}
