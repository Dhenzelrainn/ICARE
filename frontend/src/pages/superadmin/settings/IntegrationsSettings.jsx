import { useEffect, useState } from 'react'
import { Alert, AlertDescription, AlertTitle } from '../../../components/ui/alert.jsx'
import { Badge } from '../../../components/ui/badge.jsx'
import { Separator } from '../../../components/ui/separator.jsx'
import { SettingsSectionLayout } from '../../../components/superadmin/settings/SettingsSectionLayout.jsx'
import { isIntegrationStatuses } from '../../../features/superadmin/settings/integrationStatus.js'
import { requestJson } from '../../../lib/api.js'

const integrationsPath = '/api/superadmin/settings/integrations'
const services = [
  {
    name: 'supabase',
    label: 'Supabase Auth',
    description: 'Whether the sign-in service answers a health check.',
  },
  {
    name: 'redis',
    label: 'Redis',
    description: 'Whether the server data store answers a ping.',
  },
]
const statusBadges = {
  healthy: {
    label: 'Healthy',
    className: 'border-[var(--color-success)]! bg-[var(--color-success-surface)] text-[var(--color-success)]',
  },
  unavailable: {
    label: 'Unavailable',
    className: 'border-[var(--color-danger)]! bg-[var(--color-error-surface)] text-[var(--color-danger)]',
  },
  not_configured: {
    label: 'Not configured',
    className: 'border-[var(--color-muted)]! bg-[var(--color-surface)] text-[var(--color-muted)]',
  },
}

export function IntegrationsSettingsView({ result }) {
  return (
    <section
      className="settings-content__section"
      id="integrations"
      aria-labelledby="integrations-title"
    >
      <header className="settings-content__heading">
        <h2 id="integrations-title">Integrations</h2>
        <p>Connection status of the services iCare depends on.</p>
      </header>

      {result.state === 'loading' && (
        <p className="m-0" role="status" aria-busy="true">
          Checking integration status…
        </p>
      )}

      {result.state === 'unavailable' && (
        <Alert className="border-[var(--color-danger)]! bg-[var(--color-error-surface)] text-[var(--color-danger)]">
          <AlertTitle>Integration status is unavailable</AlertTitle>
          <AlertDescription className="text-[var(--color-danger)]">
            The status check could not be completed. Reload the page to check again.
          </AlertDescription>
        </Alert>
      )}

      {result.state === 'ready' && (
        <div className="settings-section-groups">
          <SettingsSectionLayout
            id="service-status"
            title="Service status"
            description="Checked when you open this section."
          >
            <div className="settings-general-fields">
              {services.map(({ name, label, description }, index) => {
                const badge = statusBadges[result.data[name].status]

                return (
                  <div className="settings-general-fields__item" key={name}>
                    {index > 0 && (
                      <Separator
                        aria-hidden="true"
                        className="settings-section-separator"
                      />
                    )}
                    <dl className="settings-general-field">
                      <div className="settings-general-field__details">
                        <dt>{label}</dt>
                        <dd className="settings-general-field__description">
                          {description}
                        </dd>
                      </div>
                      <dd className="settings-general-field__value">
                        <Badge variant="outline" className={badge.className}>
                          {badge.label}
                        </Badge>
                      </dd>
                    </dl>
                  </div>
                )
              })}
            </div>
          </SettingsSectionLayout>
        </div>
      )}
    </section>
  )
}

// Mounted only while its category is active, so each visit checks again and
// leaving aborts the request.
export function IntegrationsSettingsSection() {
  const [result, setResult] = useState({ state: 'loading', data: null })

  useEffect(() => {
    const controller = new AbortController()
    requestJson(integrationsPath, { signal: controller.signal })
      .then((response) => {
        if (!isIntegrationStatuses(response?.data)) {
          throw new Error('The integration status response is invalid.')
        }
        if (!controller.signal.aborted) {
          setResult({ state: 'ready', data: response.data })
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setResult({ state: 'unavailable', data: null })
        }
      })
    return () => controller.abort()
  }, [])

  return <IntegrationsSettingsView result={result} />
}
