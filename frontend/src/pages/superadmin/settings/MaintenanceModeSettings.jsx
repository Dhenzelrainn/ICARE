import { useEffect, useRef, useState } from 'react'
import { Alert, AlertDescription, AlertTitle } from '../../../components/ui/alert.jsx'
import { Badge } from '../../../components/ui/badge.jsx'
import { Button } from '../../../components/ui/button.jsx'
import { Input } from '../../../components/ui/input.jsx'
import { Label } from '../../../components/ui/label.jsx'
import { RadioGroup, RadioGroupItem } from '../../../components/ui/radio-group.jsx'
import {
  formatManila,
  isMaintenanceState,
  maintenanceFields,
  maintenanceSaveError,
  needsReload,
  toManilaInput,
  validateWindow,
} from '../../../features/superadmin/settings/maintenanceMode.js'
import { requestJson } from '../../../lib/api.js'
import { toast } from '../../../components/ui/toast.jsx'
import { retentionFeedback } from '../../../features/superadmin/settings/retentionFeedback.js'

const feedback = retentionFeedback(toast, 'maintenance-feedback')

const maintenancePath = '/api/superadmin/settings/maintenance'
const stateLabels = { off: 'Off', scheduled: 'Scheduled', active: 'Active' }
const confirmations = {
  start_now: 'Everyone except Super Admins will be blocked as soon as you confirm.',
  schedule: 'Everyone except Super Admins will be blocked during this window.',
  cancel: 'Portals and learning games will be available again.',
}
const primary = 'audit-retention-primary-action min-h-11 cursor-pointer'
const secondary = 'audit-retention-secondary-action min-h-11 cursor-pointer'

function formValues(data) {
  const pending = data?.state === 'scheduled' ? data.window : null
  return {
    mode: pending ? 'schedule' : 'start_now',
    startsAt: pending ? toManilaInput(pending.starts_at) : '',
    endsAt: pending ? toManilaInput(pending.ends_at) : '',
  }
}

function TimeField({ id, label, value, error, disabled, onChange }) {
  return (
    <div className="audit-retention-form-details">
      <Label htmlFor={id}>{label}</Label>
      <Input
        id={id}
        type="datetime-local"
        required
        disabled={disabled}
        value={value}
        aria-invalid={error ? 'true' : undefined}
        aria-describedby={error ? `maintenance-help ${id}-error` : 'maintenance-help'}
        onChange={(event) => onChange(event.target.value)}
        className="audit-retention-input min-h-11"
      />
      {error && (
        <p id={`${id}-error`} className="m-0 audit-retention-field__error" role="alert">
          {error}
        </p>
      )}
    </div>
  )
}

export function MaintenanceModeSettings({ initialResult }) {
  const [loadRevision, setLoadRevision] = useState(0)
  const [result, setResult] = useState(initialResult ?? { state: 'loading', data: null })
  const [values, setValues] = useState(() => formValues(initialResult?.data))
  const [action, setAction] = useState(null)
  const [busy, setBusy] = useState(false)
  const [password, setPassword] = useState('')
  const [errors, setErrors] = useState({})
  const [requestError, setRequestError] = useState('')
  const mutationId = useRef(null)
  const passwordInput = useRef(null)

  useEffect(() => {
    const controller = new AbortController()
    requestJson(maintenancePath, { signal: controller.signal })
      .then((response) => {
        if (!isMaintenanceState(response?.data)) {
          throw new Error('The maintenance response is invalid.')
        }
        setResult({ state: 'ready', data: response.data })
        setValues(formValues(response.data))
      })
      .catch(() => {
        if (!controller.signal.aborted) setResult({ state: 'unavailable', data: null })
      })
    return () => controller.abort()
  }, [loadRevision])

  useEffect(() => {
    if (action) passwordInput.current?.focus()
  }, [action])

  function reload() {
    setResult({ state: 'loading', data: null })
    setLoadRevision((value) => value + 1)
  }

  function change(patch) {
    setErrors({})
    setValues({ ...values, ...patch })
  }

  function review(next) {
    setRequestError('')
    if (next !== 'cancel') {
      const found = validateWindow({ ...values, startNow: next === 'start_now' })
      setErrors(found)
      if (Object.keys(found).length > 0) return
    }
    mutationId.current = globalThis.crypto?.randomUUID?.() ?? null
    if (!mutationId.current) {
      setRequestError('A secure change identifier could not be created. Reload the page and try again.')
      return
    }
    setAction(next)
  }

  function leaveConfirmation() {
    setAction(null)
    setPassword('')
    mutationId.current = null
  }

  async function confirm(event) {
    event.preventDefault()
    if (!action || !password || busy) return
    const csrf = document.querySelector('meta[name="csrf-token"]')?.content ?? ''
    if (!csrf) {
      setRequestError('Your session could not be verified. Reload the page and try again.')
      return
    }
    setBusy(true)
    setRequestError('')
    try {
      const response = await requestJson(
        action === 'cancel' ? `${maintenancePath}/cancel` : maintenancePath,
        {
          method: 'POST',
          body: new URLSearchParams(maintenanceFields({
            ...values,
            action,
            revision: result.data.revision,
            mutationId: mutationId.current,
            password,
            csrf,
          })),
        },
      )
      if (!isMaintenanceState(response?.data)) {
        throw new Error('The maintenance response is invalid.')
      }
      setResult({ state: 'ready', data: response.data })
      setValues(formValues(response.data))
      feedback.success(action === 'cancel'
        ? 'The maintenance window is closed.'
        : 'The maintenance window is saved.')
      leaveConfirmation()
    } catch (error) {
      setRequestError(maintenanceSaveError(error))
      if (needsReload(error)) {
        leaveConfirmation()
        reload()
      }
    } finally {
      setBusy(false)
      setPassword('')
    }
  }

  const data = result.data
  const scheduling = values.mode === 'schedule'
  const unchanged = scheduling && data?.state === 'scheduled'
    && values.startsAt === toManilaInput(data.window.starts_at)
    && values.endsAt === toManilaInput(data.window.ends_at)

  return (
    <div className="settings-operations">
      {requestError && (
        <p className="audit-retention-notice audit-retention-notice--error" role="alert">
          {requestError}
        </p>
      )}

      {result.state === 'loading' && (
        <p className="m-0" role="status" aria-busy="true">Loading maintenance settings…</p>
      )}

      {result.state === 'unavailable' && (
        <Alert className="settings-general-error border-[var(--color-danger)] bg-[var(--color-error-surface)] text-[var(--color-danger)]">
          <div className="settings-general-error__content">
            <AlertTitle>Maintenance settings are unavailable</AlertTitle>
            <AlertDescription className="text-[var(--color-danger)]">
              The current window could not be loaded. Try again.
            </AlertDescription>
            <Button type="button" variant="outline" className={secondary} onClick={reload}>
              Try again
            </Button>
          </div>
        </Alert>
      )}

      {result.state === 'ready' && (
        <>
          <div className="settings-operations__status">
            <Badge variant="outline" className="settings-status" data-state={data.state}>
              {stateLabels[data.state]}
            </Badge>
            <p className="m-0">
              {data.state === 'off' && 'No maintenance window is set.'}
              {data.state !== 'off' && (
                `${formatManila(data.window.starts_at)} to ${formatManila(data.window.ends_at)} (Asia/Manila)`
              )}
            </p>
          </div>

          {data.state !== 'active' && (
            <div className="audit-retention-form">
              <RadioGroup
                className="settings-operations__modes"
                aria-label="When maintenance starts"
                value={values.mode}
                disabled={action !== null}
                onValueChange={(mode) => change({ mode })}
              >
                <Label className="settings-operations__mode">
                  <RadioGroupItem value="start_now" />
                  Start now
                </Label>
                <Label className="settings-operations__mode">
                  <RadioGroupItem value="schedule" />
                  Schedule for later
                </Label>
              </RadioGroup>
              <p id="maintenance-help" className="m-0 settings-operations__help">
                Times are Asia/Manila. A window can last at most 72 hours.
              </p>
              <div className="settings-operations__times">
                {(scheduling || data.state === 'scheduled') && (
                  <TimeField
                    id="maintenance-starts"
                    label="Starts"
                    value={values.startsAt}
                    error={errors.startsAt}
                    disabled={action !== null || !scheduling}
                    onChange={(startsAt) => change({ startsAt })}
                  />
                )}
                {data.state === 'off' && !scheduling && (
                  <div className="audit-retention-form-details">
                    <Label htmlFor="maintenance-starts">Starts</Label>
                    <Input id="maintenance-starts" disabled value="When you confirm" className="audit-retention-input min-h-11" />
                  </div>
                )}
                <TimeField
                  id="maintenance-ends"
                  label="Ends"
                  value={values.endsAt}
                  error={errors.endsAt}
                  disabled={action !== null}
                  onChange={(endsAt) => change({ endsAt })}
                />
              </div>
            </div>
          )}

          {action ? (
            <form className="audit-retention-confirmation settings-operations__confirm" onSubmit={confirm}>
              <h4 className="m-0">Confirm this change</h4>
              <p className="m-0">{confirmations[action]}</p>
              <div className="audit-retention-form-details">
                <Label htmlFor="maintenance-password">Confirm your password</Label>
                <Input
                  ref={passwordInput}
                  id="maintenance-password"
                  type="password"
                  autoComplete="current-password"
                  required
                  disabled={busy}
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  className="audit-retention-input min-h-11 max-w-96"
                />
              </div>
              <div className="audit-retention-actions">
                <Button type="button" variant="outline" className={secondary} disabled={busy} onClick={leaveConfirmation}>
                  Go back
                </Button>
                <Button type="submit" className={primary} disabled={busy || !password}>
                  {busy ? 'Saving…' : 'Confirm change'}
                </Button>
              </div>
            </form>
          ) : (
            <div className="audit-retention-actions audit-retention-actions--review">
              {data.state !== 'off' && (
                <Button
                  type="button"
                  variant={data.state === 'active' ? 'default' : 'outline'}
                  className={data.state === 'active' ? primary : secondary}
                  onClick={() => review('cancel')}
                >
                  {data.state === 'active' ? 'End maintenance now' : 'Cancel scheduled window'}
                </Button>
              )}
              {data.state !== 'active' && (
                <Button type="button" className={primary} disabled={unchanged} onClick={() => review(values.mode)}>
                  {scheduling ? 'Save schedule' : 'Start maintenance'}
                </Button>
              )}
            </div>
          )}
        </>
      )}
    </div>
  )
}
