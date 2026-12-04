import { useEffect, useRef, useState } from 'react'
import { Alert, AlertDescription, AlertTitle } from '../components/ui/alert.jsx'
import { Badge } from '../components/ui/badge.jsx'
import { Button } from '../components/ui/button.jsx'
import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbList,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from '../components/ui/breadcrumb.jsx'
import { Card, CardContent } from '../components/ui/card.jsx'
import { Input } from '../components/ui/input.jsx'
import { Label } from '../components/ui/label.jsx'
import { Separator } from '../components/ui/separator.jsx'
import { Switch } from '../components/ui/switch.jsx'
import { toast } from '../components/ui/toast.jsx'
import {
  getInitialRetentionDays,
  isRetentionReviewDisabled,
  parseRetentionDays,
} from '../features/settingsAudit.js'
import {
  getNotificationPreference,
  notifyNotificationSaveState,
  saveNotificationPreference,
  shouldReloadNotificationPreference,
} from '../features/notificationPreferences.js'
import { requestJson } from '../lib/api.js'
import {
  Bell,
  Database,
  Plug,
  Server,
  Settings2,
  ShieldCheck,
} from 'lucide-react'
import './SuperAdminSettings.css'

const retentionPath = '/api/superadmin/settings/audit-retention'
const generalSettingsPath = '/api/superadmin/settings/general'
const settingsCategories = [
  {
    id: 'general',
    label: 'General',
    icon: Settings2,
    available: true,
  },
  {
    id: 'security-access',
    label: 'Security & Access',
    icon: ShieldCheck,
    available: false,
  },
  {
    id: 'system-operations',
    label: 'System Operations',
    icon: Server,
    available: false,
  },
  {
    id: 'data-management',
    label: 'Data Management',
    icon: Database,
    available: true,
  },
  {
    id: 'integrations',
    label: 'Integrations',
    icon: Plug,
    available: false,
  },
  {
    id: 'notifications',
    label: 'Notifications',
    icon: Bell,
    available: true,
  },
]
const notificationEventGroups = [
  {
    id: 'security-access',
    title: 'Security & Access',
    events: [
      { id: 'account-lockouts', label: 'Account lockouts' },
      { id: 'security-policy-changes', label: 'Security policy changes' },
    ],
  },
  {
    id: 'system-health',
    title: 'System Health',
    events: [
      {
        id: 'service-availability',
        label: 'Supabase or Redis unavailable and recovery',
      },
      { id: 'critical-application-errors', label: 'Critical application errors' },
    ],
  },
  {
    id: 'data-management',
    title: 'Data Management',
    events: [{
      id: 'retention-change',
      label: 'Retention-change alerts',
      available: true,
      description: 'Receive an in-app alert after a Settings audit-retention policy change commits.',
    }],
  },
  {
    id: 'maintenance',
    title: 'Maintenance',
    events: [{
      id: 'scheduled-maintenance',
      label: 'Scheduled maintenance, start, and end',
    }],
  },
]
const generalSettingFields = [
  {
    id: 'application',
    title: 'Application',
    description: 'Application identity and host runtime details.',
    fields: [
      {
        label: 'Application name',
        description: 'Name used to identify the application.',
        name: 'application_name',
      },
      {
        label: 'Application version',
        description: 'Release version reported by the application.',
        name: 'application_version',
      },
      {
        label: 'Environment',
        description: 'Environment value reported by the app runtime.',
        name: 'environment',
      },
      {
        label: 'System timezone',
        description: 'Time zone detected by the host.',
        name: 'system_timezone',
      },
    ],
  },
  {
    id: 'regional-display',
    title: 'Regional display',
    description: 'Language and display-format defaults reported for this installation.',
    fields: [
      {
        label: 'Language',
        description: 'Default interface language documented by the application.',
        name: 'language',
      },
      {
        label: 'Date format',
        description: 'Preferred format for displaying dates.',
        name: 'date_format',
      },
      {
        label: 'Time format',
        description: 'Preferred format for displaying times.',
        name: 'time_format',
      },
    ],
  },
]
const generalSettingSources = new Set([
  'document_default',
  'not_configured',
  'product_identity',
  'runtime_configuration',
  'system_default',
])
const generalSettingNames = [
  'application_name',
  'application_version',
  'environment',
  'system_timezone',
  'language',
  'date_format',
  'time_format',
]
const dateTime = new Intl.DateTimeFormat(undefined, {
  year: 'numeric',
  month: 'short',
  day: 'numeric',
  hour: 'numeric',
  minute: '2-digit',
  timeZoneName: 'short',
})

function resolveSettingsCategory(hash) {
  return settingsCategories.find(({ id }) => hash === `#${id}`)?.id ?? 'general'
}

function initialSettingsSection() {
  if (typeof window === 'undefined') return 'general'
  return resolveSettingsCategory(window.location.hash)
}

function writeSettingsHash(sectionId, replace = false) {
  const url = new URL(window.location.href)
  url.hash = sectionId
  window.history[replace ? 'replaceState' : 'pushState'](
    window.history.state,
    '',
    `${url.pathname}${url.search}${url.hash}`,
  )
}

function SettingsCategoryUnavailable({ id, label }) {
  return (
    <section
      className="settings-content__section"
      id={id}
      aria-labelledby={`${id}-title`}
    >
      <header className="settings-content__heading">
        <h2 id={`${id}-title`}>{label}</h2>
      </header>
      <p className="settings-category-unavailable" role="status">
        Settings for this category are not available yet.
      </p>
    </section>
  )
}

function DataManagementSettingsSection({ children }) {
  return (
    <section
      className="settings-content__section settings-data-management"
      id="data-management"
      aria-labelledby="data-management-title"
    >
      <header className="settings-content__heading">
        <h2 id="data-management-title">Data Management</h2>
        <p>Manage Settings audit-event retention.</p>
      </header>
      {children}
    </section>
  )
}

function isGeneralSettings(value) {
  if (
    typeof value !== 'object'
    || value === null
    || Array.isArray(value)
    || Object.keys(value).sort().join(',') !== [...generalSettingNames].sort().join(',')
  ) {
    return false
  }

  for (const name of generalSettingNames) {
    const metadata = value[name]
    const expectedKeys = name === 'language'
      ? 'display_name,source,value'
      : 'source,value'
    if (
      typeof metadata !== 'object'
      || metadata === null
      || Array.isArray(metadata)
      || Object.keys(metadata).sort().join(',') !== expectedKeys
      || !generalSettingSources.has(metadata.source)
      || (
        metadata.source === 'not_configured'
          ? metadata.value !== null
          : typeof metadata.value !== 'string' || metadata.value.length === 0
      )
    ) {
      return false
    }
  }

  return value.application_name.value === 'iCare'
    && value.application_name.source === 'product_identity'
    && value.application_version.source === 'not_configured'
    && value.environment.source in {
      runtime_configuration: true,
      system_default: true,
    }
    && ['not_configured', 'system_default'].includes(
      value.system_timezone.source,
    )
    && value.language.value === 'en'
    && value.language.display_name === 'English'
    && value.language.source === 'document_default'
    && value.date_format.source === 'not_configured'
    && value.time_format.source === 'not_configured'
}

function SettingsSectionLayout({ id, title, description, children }) {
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

export function GeneralSettingsSection({ result, onRetry }) {
  return (
    <section
      className="settings-content__section settings-general"
      id="general"
      aria-labelledby="general-title"
    >
      <header className="settings-content__heading">
        <h2 id="general-title">General</h2>
        <p>Application identity and regional display defaults.</p>
      </header>

      {result.state === 'loading' && (
        <p className="m-0" role="status" aria-busy="true">
          Loading General settings…
        </p>
      )}

      {result.state === 'unavailable' && (
        <Alert className="settings-general-error border-[var(--color-danger)] bg-[var(--color-error-surface)] text-[var(--color-danger)]">
          <div className="settings-general-error__content">
            <AlertTitle>General settings are unavailable</AlertTitle>
            <AlertDescription className="text-[var(--color-danger)]">
              The application details could not be loaded. Try again.
            </AlertDescription>
            <Button
              type="button"
              variant="outline"
              className="settings-general-retry min-h-11 cursor-pointer"
              onClick={onRetry}
            >
              Try again
            </Button>
          </div>
        </Alert>
      )}

      {result.state === 'ready' && (
        <div className="settings-section-groups">
          {generalSettingFields.map(({ id, title, description, fields }) => (
            <SettingsSectionLayout
              key={id}
              id={id}
              title={title}
              description={description}
            >
              <div className="settings-general-fields">
                {fields.map(
                  ({ label, description: fieldDescription, name }, index) => {
                    const metadata = result.data[name]
                    const value = metadata.value === null
                      ? 'Not configured'
                      : metadata.display_name ?? metadata.value

                    return (
                      <div
                        className="settings-general-fields__item"
                        key={name}
                      >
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
                              {fieldDescription}
                            </dd>
                          </div>
                          <dd className="settings-general-field__value">
                            {value}
                          </dd>
                        </dl>
                      </div>
                    )
                  },
                )}
              </div>
            </SettingsSectionLayout>
          ))}
        </div>
      )}
    </section>
  )
}

export function NotificationsSettingsSection({
  result,
  saveState,
  onToggle,
  onRetry,
}) {
  const isSaving = saveState === 'saving' || saveState === 'reconciling'

  return (
    <section
      className="settings-content__section settings-notifications"
      id="notifications"
      aria-labelledby="notifications-title"
    >
      <header className="settings-content__heading">
        <h2 id="notifications-title">Notifications</h2>
        <p>Choose which operational alerts you receive in iCare.</p>
      </header>

      <div className="settings-section-groups">
        <SettingsSectionLayout
          id="operational-alerts"
          title="Operational alerts"
          description="Only committed Settings audit-retention changes are active. Other event types are coming soon."
        >
          {result.state === 'unavailable' && (
            <Alert className="settings-notification-error border-[var(--color-danger)] bg-[var(--color-error-surface)] text-[var(--color-danger)]">
              <div className="settings-notification-error__content">
                <AlertTitle>Notification settings are unavailable</AlertTitle>
                <AlertDescription className="text-[var(--color-danger)]">
                  The retention-change preference could not be loaded or checked.
                  Try again before changing it.
                </AlertDescription>
                <Button
                  type="button"
                  variant="outline"
                  className="settings-notification-retry min-h-11 cursor-pointer"
                  onClick={onRetry}
                >
                  Try again
                </Button>
              </div>
            </Alert>
          )}

          <div className="settings-notification-groups">
            {notificationEventGroups.map(({ id, title, events }) => (
              <section
                className="settings-notification-group"
                key={id}
                aria-labelledby={`notification-group-${id}`}
              >
                <h4 id={`notification-group-${id}`}>{title}</h4>
                <ul className="settings-notification-list">
                  {events.map((event) => {
                    const labelId = event.available
                      ? 'notification-retention-label'
                      : undefined
                    const descriptionId = event.available
                      ? 'notification-retention-description'
                      : undefined

                    return (
                      <li
                        className="settings-notification-row"
                        key={event.id}
                      >
                        <div className="settings-notification-row__copy">
                          <p
                            className="settings-notification-row__label"
                            id={labelId}
                          >
                            {event.label}
                          </p>
                          {event.description && (
                            <p
                              className="settings-notification-row__description"
                              id={descriptionId}
                            >
                              {event.description}
                            </p>
                          )}
                        </div>
                        <div className="settings-notification-row__control">
                          {event.available ? (
                            result.state === 'ready' ? (
                              <Switch
                                className="settings-notification-switch"
                                size="lg"
                                checked={result.enabled}
                                disabled={isSaving}
                                aria-busy={isSaving}
                                aria-labelledby={labelId}
                                aria-describedby={descriptionId}
                                onCheckedChange={onToggle}
                              />
                            ) : (
                              <span
                                className="settings-notification-row__state"
                                role={result.state === 'loading' ? 'status' : undefined}
                                aria-busy={result.state === 'loading' || undefined}
                              >
                                {result.state === 'loading'
                                  ? 'Loading retention-change alert preference…'
                                  : 'Unavailable'}
                              </span>
                            )
                          ) : (
                            <Badge
                              className="settings-coming-soon"
                              variant="outline"
                            >
                              Coming soon
                            </Badge>
                          )}
                        </div>
                      </li>
                    )
                  })}
                </ul>
              </section>
            ))}
          </div>
        </SettingsSectionLayout>
      </div>
    </section>
  )
}

function csrfToken() {
  return document.querySelector('meta[name="csrf-token"]')?.content ?? ''
}

function isRetentionPolicy(value) {
  return Number.isInteger(value?.active_days)
    && (value.pending_days === null || Number.isInteger(value.pending_days))
    && (value.pending_effective_at === null
      || typeof value.pending_effective_at === 'string')
    && Number.isSafeInteger(value.revision)
    && value.revision >= 0
}

function formatDate(value) {
  const parsed = new Date(value)
  return Number.isNaN(parsed.getTime()) ? 'Unavailable' : dateTime.format(parsed)
}

function validPreview(data, retentionDays, revision) {
  return data?.requested_days === retentionDays
    && data?.revision === revision
    && Number.isInteger(data?.affected_count)
    && data.affected_count >= 0
    && Number.isInteger(data?.held_count)
    && data.held_count >= 0
    && data.held_count <= data.affected_count
    && Number.isFinite(Date.parse(data?.effective_at))
    && Number.isFinite(Date.parse(data?.cutoff_at))
    && typeof data?.preview_receipt === 'string'
    && data.preview_receipt.length > 0
}

function previewErrorMessage(error) {
  if (error.status === 409) {
    return 'The retention policy changed. Review the current policy and preview again.'
  }
  return 'The impact preview is unavailable right now. Try again.'
}

function applyErrorMessage(error) {
  if (error.status === 403) return 'Password confirmation failed. Check your password and try again.'
  if (error.status === 409) {
    return 'The retention policy changed. Review the current policy and preview again.'
  }
  if (error.status === 400) return 'Check the retention period and try again.'
  return 'The result could not be confirmed. Retry this same change to check its status.'
}

function retentionSummary(policy) {
  const rows = [
    ['Current retention period', `${policy.active_days} days`],
  ]
  if (policy.pending_days !== null) {
    rows.push(
      ['Scheduled period', `${policy.pending_days} days`],
      ['Scheduled to take effect', formatDate(policy.pending_effective_at)],
    )
  }
  return rows
}

export default function SuperAdminSettings() {
  const [loadRevision, setLoadRevision] = useState(0)
  const [result, setResult] = useState({ state: 'loading', policy: null })
  const [generalLoadRevision, setGeneralLoadRevision] = useState(0)
  const [generalResult, setGeneralResult] = useState({
    state: 'loading',
    data: null,
  })
  const [notificationLoadRevision, setNotificationLoadRevision] = useState(0)
  const [notificationResult, setNotificationResult] = useState({
    state: 'loading',
    enabled: null,
  })
  const [notificationSaveState, setNotificationSaveState] = useState('idle')
  const [activeSection, setActiveSection] = useState(initialSettingsSection)
  const [retentionValue, setRetentionValue] = useState('365')
  const [step, setStep] = useState('editing')
  const [preview, setPreview] = useState(null)
  const [password, setPassword] = useState('')
  const [validationError, setValidationError] = useState('')
  const [requestError, setRequestError] = useState('')
  const [successMessage, setSuccessMessage] = useState('')
  const mutationId = useRef(null)
  const passwordInput = useRef(null)
  const notificationSaveInFlight = useRef(false)

  useEffect(() => {
    const controller = new AbortController()
    requestJson(retentionPath, { signal: controller.signal })
      .then((response) => {
        if (!isRetentionPolicy(response?.data)) {
          throw new Error('The retention policy response is invalid.')
        }
        setResult({ state: 'ready', policy: response.data })
        setRetentionValue(String(getInitialRetentionDays(response.data)))
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setResult({ state: 'unavailable', policy: null })
        }
      })
    return () => controller.abort()
  }, [loadRevision])

  useEffect(() => {
    const controller = new AbortController()
    requestJson(generalSettingsPath, { signal: controller.signal })
      .then((response) => {
        if (!isGeneralSettings(response?.data)) {
          throw new Error('The General settings response is invalid.')
        }
        setGeneralResult({ state: 'ready', data: response.data })
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setGeneralResult({ state: 'unavailable', data: null })
        }
      })
    return () => controller.abort()
  }, [generalLoadRevision])

  useEffect(() => {
    if (
      activeSection !== 'notifications'
      || notificationResult.state !== 'loading'
    ) {
      return undefined
    }

    const controller = new AbortController()
    getNotificationPreference(requestJson, { signal: controller.signal })
      .then((preference) => {
        if (!controller.signal.aborted) {
          setNotificationResult({ state: 'ready', enabled: preference.enabled })
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setNotificationResult({ state: 'unavailable', enabled: null })
        }
      })

    return () => controller.abort()
  }, [activeSection, notificationLoadRevision, notificationResult.state])

  useEffect(() => {
    function syncActiveSection() {
      const nextSection = resolveSettingsCategory(window.location.hash)
      setActiveSection(nextSection)
      if (window.location.hash !== `#${nextSection}`) {
        writeSettingsHash(nextSection, true)
      }
    }

    syncActiveSection()
    window.addEventListener('hashchange', syncActiveSection)
    window.addEventListener('popstate', syncActiveSection)
    return () => {
      window.removeEventListener('hashchange', syncActiveSection)
      window.removeEventListener('popstate', syncActiveSection)
    }
  }, [])

  useEffect(() => {
    if (step === 'confirming') passwordInput.current?.focus()
  }, [step])

  function reloadPolicy() {
    setPreview(null)
    setPassword('')
    setStep('editing')
    setResult({ state: 'loading', policy: null })
    setLoadRevision((value) => value + 1)
  }

  function reloadGeneralSettings() {
    setGeneralResult({ state: 'loading', data: null })
    setGeneralLoadRevision((value) => value + 1)
  }

  function updateNotificationFeedback(nextState) {
    setNotificationSaveState(nextState)
    notifyNotificationSaveState(nextState, toast)
  }

  function reloadNotificationPreference() {
    if (notificationSaveInFlight.current) return
    setNotificationResult({ state: 'loading', enabled: null })
    updateNotificationFeedback('idle')
    setNotificationLoadRevision((value) => value + 1)
  }

  async function updateNotificationPreference(enabled) {
    if (
      notificationSaveInFlight.current
      || notificationResult.state !== 'ready'
      || enabled === notificationResult.enabled
    ) {
      return
    }

    const token = csrfToken()
    if (!token) {
      updateNotificationFeedback('error')
      return
    }

    notificationSaveInFlight.current = true
    updateNotificationFeedback('saving')
    try {
      const preference = await saveNotificationPreference(enabled, token)
      setNotificationResult({ state: 'ready', enabled: preference.enabled })
      updateNotificationFeedback('saved')
    } catch (error) {
      if (!shouldReloadNotificationPreference(error)) {
        updateNotificationFeedback('error')
        return
      }

      updateNotificationFeedback('reconciling')
      try {
        const preference = await getNotificationPreference()
        setNotificationResult({ state: 'ready', enabled: preference.enabled })
        updateNotificationFeedback('reconciled')
      } catch {
        setNotificationResult({ state: 'unavailable', enabled: null })
        updateNotificationFeedback('idle')
      }
    } finally {
      notificationSaveInFlight.current = false
    }
  }

  function navigateToSettingsCategory(event, sectionId) {
    if (
      event.button !== 0
      || event.metaKey
      || event.ctrlKey
      || event.shiftKey
      || event.altKey
    ) {
      return
    }

    event.preventDefault()
    if (window.location.hash !== `#${sectionId}`) {
      writeSettingsHash(sectionId)
    }
    setActiveSection(sectionId)
  }

  function editRetentionValue(event) {
    setRetentionValue(event.target.value)
    setStep('editing')
    setPreview(null)
    setPassword('')
    setValidationError('')
    setRequestError('')
    setSuccessMessage('')
    mutationId.current = null
  }

  async function reviewChange(event) {
    event.preventDefault()
    if (step === 'previewing' || step === 'submitting') return
    setValidationError('')
    setRequestError('')
    setSuccessMessage('')

    const retentionDays = parseRetentionDays(retentionValue)
    if (retentionDays === null) {
      setValidationError('Enter a whole number from 180 through 1,095.')
      return
    }

    const policy = result.policy
    const existingTarget = policy.pending_days ?? policy.active_days
    if (retentionDays === existingTarget) {
      setValidationError('This period is already active or scheduled.')
      return
    }

    if (!csrfToken()) {
      setRequestError('Your session could not be verified. Reload the page and try again.')
      return
    }

    mutationId.current = globalThis.crypto?.randomUUID?.() ?? null
    if (!mutationId.current) {
      setRequestError('A secure change identifier could not be created. Reload the page and try again.')
      return
    }

    if (retentionDays < policy.active_days) {
      setStep('previewing')
      try {
        const response = await requestJson(`${retentionPath}/preview`, {
          method: 'POST',
          body: new URLSearchParams({
            retention_days: String(retentionDays),
            csrf_token: csrfToken(),
          }),
        })
        if (!validPreview(response?.data, retentionDays, policy.revision)) {
          throw new Error('The impact preview response is invalid.')
        }
        setPreview(response.data)
        setStep('confirming')
      } catch (error) {
        setRequestError(previewErrorMessage(error))
        setStep('editing')
        setPreview(null)
        mutationId.current = null
        if (error.status === 409) reloadPolicy()
      }
      return
    }

    setPreview(null)
    setStep('confirming')
  }

  async function confirmChange(event) {
    event.preventDefault()
    if (step !== 'confirming') return

    const retentionDays = parseRetentionDays(retentionValue)
    if (retentionDays === null) {
      setValidationError('Enter a whole number from 180 through 1,095.')
      setStep('editing')
      return
    }

    const policy = result.policy
    const requiresPreview = retentionDays < policy.active_days
    if (
      requiresPreview
      && (
        !preview
        || preview.requested_days !== retentionDays
        || preview.revision !== policy.revision
      )
    ) {
      setRequestError('Preview this shorter period before confirming it.')
      setStep('editing')
      setPreview(null)
      mutationId.current = null
      return
    }

    const csrf = csrfToken()
    if (!csrf || !password || !mutationId.current) {
      setRequestError('Enter your password and verify your session before confirming.')
      return
    }

    setRequestError('')
    setSuccessMessage('')
    setStep('submitting')
    const fields = {
      retention_days: String(retentionDays),
      password,
      expected_revision: String(preview?.revision ?? policy.revision),
      mutation_id: mutationId.current,
      csrf_token: csrf,
    }
    if (preview) fields.preview_receipt = preview.preview_receipt

    try {
      const response = await requestJson(retentionPath, {
        method: 'POST',
        body: new URLSearchParams(fields),
      })
      if (!isRetentionPolicy(response?.data)) {
        throw new Error('The retention policy response is invalid.')
      }
      setResult({ state: 'ready', policy: response.data })
      setRetentionValue(String(getInitialRetentionDays(response.data)))
      setSuccessMessage(response.data.changed
        ? response.data.pending_days === null
          ? 'The retention policy is active.'
          : `The change is scheduled for ${formatDate(response.data.pending_effective_at)}.`
        : 'The retention policy did not need to change.')
      setStep('editing')
      setPreview(null)
      setRequestError('')
      mutationId.current = null
    } catch (error) {
      setRequestError(applyErrorMessage(error))
      if (error.status === 409) {
        mutationId.current = null
        reloadPolicy()
      } else {
        setStep('confirming')
      }
    } finally {
      setPassword('')
    }
  }

  const policy = result.policy
  const parsedDays = parseRetentionDays(retentionValue)
  const isShortening = policy !== null
    && parsedDays !== null
    && parsedDays < policy.active_days
  const busy = step === 'previewing' || step === 'submitting'
  const overviewAuditPeriod = result.state === 'ready'
    ? `${policy.active_days} days`
    : result.state === 'loading'
      ? 'Loading…'
      : 'Unavailable'
  const overviewRows = [
    ['Settings audit events', overviewAuditPeriod],
    ['Session activity', '30 days'],
    ['Reduction grace period', '7 days'],
  ]
  const activeCategory = settingsCategories.find(
    ({ id }) => id === activeSection,
  ) ?? settingsCategories[0]

  return (
    <section
      className="superadmin-settings-page min-w-0 space-y-6"
      aria-labelledby="settings-title"
    >
      <header className="settings-page-heading">
        <Breadcrumb className="settings-breadcrumb">
          <BreadcrumbList>
            <BreadcrumbItem>System Management</BreadcrumbItem>
            <BreadcrumbSeparator>/</BreadcrumbSeparator>
            <BreadcrumbItem>
              <BreadcrumbPage>Settings</BreadcrumbPage>
            </BreadcrumbItem>
          </BreadcrumbList>
        </Breadcrumb>
        <div className="space-y-2">
          <h1 id="settings-title">Settings</h1>
          <p className="m-0 max-w-prose text-[var(--color-text)]">
            Manage platform settings. Some sections are coming soon.
          </p>
        </div>
      </header>
      <Separator className="settings-page-divider" />

      <div className="settings-layout min-w-0">
        <nav className="settings-section-nav" aria-label="Settings sections">
          <ul className="settings-section-nav__list">
            {settingsCategories.map(({ id, label, icon: Icon, available }) => (
              <li key={label} className="settings-section-nav__item">
                <a
                  className="settings-section-nav__link"
                  href={`#${id}`}
                  id={`settings-nav-${id}`}
                  data-status={available ? undefined : 'coming-soon'}
                  aria-current={
                    activeSection === id ? 'location' : undefined
                  }
                  onClick={(event) =>
                    navigateToSettingsCategory(event, id)
                  }
                >
                  <Icon aria-hidden="true" focusable="false" />
                  <span className="settings-section-nav__label">{label}</span>
                  {!available && (
                    <Badge
                      className="settings-coming-soon"
                      variant="outline"
                    >
                      Coming soon
                    </Badge>
                  )}
                </a>
              </li>
            ))}
          </ul>
        </nav>

        <div className="settings-content min-w-0">
          {activeSection === 'general' && (
            <GeneralSettingsSection
              result={generalResult}
              onRetry={reloadGeneralSettings}
            />
          )}

          {activeSection === 'notifications' && (
            <NotificationsSettingsSection
              result={notificationResult}
              saveState={notificationSaveState}
              onToggle={updateNotificationPreference}
              onRetry={reloadNotificationPreference}
            />
          )}

          {activeSection === 'data-management' && (
            <DataManagementSettingsSection>
              <div className="settings-section-groups">
                <SettingsSectionLayout
                  id="audit-event-retention"
                  title="Audit event retention"
                  description="Manage how long Settings audit events are stored."
                >
                {result.state === 'loading' && (
                  <p className="m-0" role="status" aria-busy="true">
                    Loading Settings audit retention policy…
                  </p>
                )}

                {result.state === 'unavailable' && (
                  <div className="space-y-3">
                    <p className="m-0" role="alert">
                      Settings are unavailable right now.
                    </p>
                    <Button
                      type="button"
                      variant="outline"
                      className="audit-retention-secondary-action min-h-11 cursor-pointer"
                      onClick={reloadPolicy}
                    >
                      Try again
                    </Button>
                  </div>
                )}

                {result.state === 'ready' && (
                  <>
                    {successMessage && (
                      <p
                        className="audit-retention-notice audit-retention-notice--success"
                        role="status"
                      >
                        {successMessage}
                      </p>
                    )}
                    {requestError && (
                      <p
                        className="audit-retention-notice audit-retention-notice--error"
                        role="alert"
                      >
                        {requestError}
                      </p>
                    )}

                    <dl className="audit-retention-policy">
                      {retentionSummary(policy).map(([label, value], index) => (
                        <div className="audit-retention-policy__item" key={label}>
                          {index > 0 && (
                            <Separator
                              aria-hidden="true"
                              className="settings-section-separator"
                            />
                          )}
                          <div className="audit-retention-policy__row">
                            <dt>{label}</dt>
                            <dd>{value}</dd>
                          </div>
                        </div>
                      ))}
                    </dl>

                    <Separator
                      aria-hidden="true"
                      className="settings-section-separator"
                    />

                    <form
                      className="audit-retention-form"
                      noValidate
                      onSubmit={step === 'editing' ? reviewChange : confirmChange}
                    >
                      <div className="audit-retention-form-row">
                        <div className="audit-retention-form-details">
                          <Label htmlFor="retention-days">
                            Retention period
                          </Label>
                          <p id="retention-days-help" className="m-0">
                            Enter a whole number from 180 through 1,095 days.
                          </p>
                          {validationError && (
                            <p
                              id="retention-days-error"
                              className="m-0 audit-retention-field__error"
                              role="alert"
                            >
                              {validationError}
                            </p>
                          )}
                        </div>
                        <div className="audit-retention-form-control">
                          <div className="audit-retention-input-row">
                            <Input
                              id="retention-days"
                              name="retention_days"
                              type="number"
                              min="180"
                              max="1095"
                              step="1"
                              inputMode="numeric"
                              required
                              value={retentionValue}
                              aria-invalid={validationError ? 'true' : undefined}
                              aria-describedby={
                                validationError
                                  ? 'retention-days-help retention-days-error'
                                  : 'retention-days-help'
                              }
                              disabled={busy}
                              onChange={editRetentionValue}
                              className="audit-retention-input min-h-11 max-w-48"
                            />
                            <span aria-hidden="true">days</span>
                          </div>
                        </div>
                      </div>

                      {(step === 'confirming' || step === 'submitting') && (
                        <section
                          className="audit-retention-confirmation space-y-4"
                          aria-labelledby="retention-confirmation-title"
                        >
                          <h4
                            id="retention-confirmation-title"
                            className="m-0"
                          >
                            Confirm this change
                          </h4>
                          {isShortening ? (
                            <div className="audit-retention-preview">
                              <p className="m-0">
                                {preview.affected_count} audit events would reach
                                the retention cutoff. {preview.held_count} of
                                those events have an investigation hold and will
                                be kept.
                              </p>
                              <p className="m-0">
                                The shorter period starts after a seven-day grace
                                period, on {formatDate(preview.effective_at)}.
                              </p>
                            </div>
                          ) : (
                            <p className="m-0">
                              {policy.pending_days !== null
                                ? `This change cancels the scheduled ${policy.pending_days}-day period and applies ${retentionDaysLabel(parsedDays)} immediately.`
                                : `The ${retentionDaysLabel(parsedDays)} retention period will apply immediately.`}
                              </p>
                            )}
                          <div className="audit-retention-form-row">
                            <div className="audit-retention-form-details">
                              <Label htmlFor="retention-password">
                                Confirm your password
                              </Label>
                              <p id="retention-password-help" className="m-0">
                                Enter your current Super Admin password to
                                continue.
                              </p>
                            </div>
                            <div className="audit-retention-form-control">
                              <Input
                                ref={passwordInput}
                                id="retention-password"
                                name="password"
                                type="password"
                                autoComplete="current-password"
                                required
                                value={password}
                                disabled={busy}
                                onChange={(event) =>
                                  setPassword(event.target.value)
                                }
                                aria-describedby="retention-password-help"
                                className="audit-retention-input min-h-11 max-w-96"
                              />
                            </div>
                          </div>
                          <div className="audit-retention-actions">
                            <Button
                              type="button"
                              variant="outline"
                              className="audit-retention-secondary-action min-h-11 w-full cursor-pointer sm:w-auto"
                              disabled={busy}
                              onClick={() => {
                                setStep('editing')
                                setPreview(null)
                                setPassword('')
                                setRequestError('')
                                mutationId.current = null
                              }}
                            >
                              Edit period
                            </Button>
                            <Button
                              type="submit"
                              className="audit-retention-primary-action min-h-11 w-full cursor-pointer sm:w-auto"
                              disabled={busy || !password}
                            >
                              {step === 'submitting'
                                ? 'Saving policy…'
                                : 'Confirm change'}
                            </Button>
                          </div>
                        </section>
                      )}

                      {step !== 'confirming' && step !== 'submitting' && (
                        <div className="audit-retention-actions audit-retention-actions--review">
                            <Button
                              type="submit"
                              className="audit-retention-primary-action min-h-11 w-full cursor-pointer sm:w-auto"
                              disabled={isRetentionReviewDisabled(
                                policy,
                                parsedDays,
                                busy,
                              )}
                            >
                              {step === 'previewing'
                                ? 'Preparing impact preview…'
                                : isShortening
                                ? 'Preview shorter period'
                                : 'Review change'}
                          </Button>
                        </div>
                      )}
                    </form>
                  </>
                )}
                </SettingsSectionLayout>

                <SettingsSectionLayout
                  id="retention-overview"
                  title="Retention overview"
                  description="Current retention values for Settings audit history and session activity."
                >
                  <dl className="settings-retention-overview">
                    {overviewRows.map(([label, value]) => (
                      <div key={label}>
                        <dt>{label}</dt>
                        <dd>{value}</dd>
                      </div>
                    ))}
                  </dl>
                </SettingsSectionLayout>

                <SettingsSectionLayout
                  id="policy-information"
                  title="Policy information"
                  description="What this policy covers and when it applies."
                >
                  <ul className="m-0 list-disc space-y-2 ps-5 text-[var(--color-text)]">
                    <li>
                      Settings audit events are kept for the active period shown
                      above. You can set this period from 180 to 1,095 days.
                    </li>
                    <li>
                      Shorter periods take effect after a seven-day grace
                      period. Events under an active investigation hold are not
                      deleted.
                    </li>
                    <li>
                      Session activity has a separate 30-day retention period.
                    </li>
                    <li>
                      Student records and accounts are not affected by this
                      Settings audit policy.
                    </li>
                  </ul>
                </SettingsSectionLayout>
              </div>
            </DataManagementSettingsSection>
          )}

          {!activeCategory.available && (
            <SettingsCategoryUnavailable
              id={activeCategory.id}
              label={activeCategory.label}
            />
          )}
        </div>
      </div>
    </section>
  )
}

function retentionDaysLabel(value) {
  return `${value} days`
}
