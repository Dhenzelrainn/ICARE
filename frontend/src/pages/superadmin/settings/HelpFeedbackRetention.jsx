import { useEffect, useRef, useState } from 'react'
import { Button } from '../../../components/ui/button.jsx'
import { Input } from '../../../components/ui/input.jsx'
import { Label } from '../../../components/ui/label.jsx'
import { Separator } from '../../../components/ui/separator.jsx'
import { toast } from '../../../components/ui/toast.jsx'
import {
  describeRetentionImpact,
  helpFeedbackRetentionBounds as bounds,
  helpFeedbackRetentionError,
  isHelpFeedbackRetentionPolicy,
  isHelpFeedbackRetentionPreview,
  parseHelpFeedbackRetentionDays,
} from '../../../features/superadmin/settings/helpFeedbackRetention.js'
import { retentionFeedback } from '../../../features/superadmin/settings/retentionFeedback.js'
import { requestJson } from '../../../lib/api.js'

const retentionPath = '/api/superadmin/settings/retention/help-feedback'
const feedback = retentionFeedback(toast, 'report-retention-feedback')
const dateTime = new Intl.DateTimeFormat(undefined, {
  year: 'numeric', month: 'short', day: 'numeric',
  hour: 'numeric', minute: '2-digit', timeZoneName: 'short',
})
const primaryClass = 'audit-retention-primary-action min-h-11 w-full cursor-pointer sm:w-auto'
const secondaryClass = 'audit-retention-secondary-action min-h-11 w-full cursor-pointer sm:w-auto'

function csrfToken() {
  return document.querySelector('meta[name="csrf-token"]')?.content ?? ''
}

export function HelpFeedbackRetention() {
  const [loadRevision, setLoadRevision] = useState(0)
  const [result, setResult] = useState({ state: 'loading', policy: null })
  const [value, setValue] = useState('')
  const [step, setStep] = useState('editing')
  const [preview, setPreview] = useState(null)
  const [password, setPassword] = useState('')
  const mutationId = useRef(null)
  const passwordInput = useRef(null)

  useEffect(() => {
    const controller = new AbortController()
    requestJson(retentionPath, { signal: controller.signal })
      .then((response) => {
        if (!isHelpFeedbackRetentionPolicy(response?.data)) {
          throw new Error('The retention policy response is invalid.')
        }
        setResult({ state: 'ready', policy: response.data })
        setValue(String(response.data.pending_days ?? response.data.active_days))
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setResult({ state: 'unavailable', policy: null })
        }
      })
    return () => controller.abort()
  }, [loadRevision])

  useEffect(() => {
    if (step === 'confirming') passwordInput.current?.focus()
  }, [step])

  function resetConfirmation() {
    setStep('editing')
    setPreview(null)
    setPassword('')
    mutationId.current = null
  }

  function reload() {
    resetConfirmation()
    setResult({ state: 'loading', policy: null })
    setLoadRevision((revision) => revision + 1)
  }

  async function requestPreview(days) {
    feedback.clear()
    mutationId.current = globalThis.crypto?.randomUUID?.() ?? null
    if (!csrfToken() || !mutationId.current) {
      feedback.error('Your session could not be verified. Reload the page and try again.')
      return
    }
    setStep('previewing')
    try {
      const response = await requestJson(`${retentionPath}/preview`, {
        method: 'POST',
        body: new URLSearchParams({
          retention_days: String(days),
          csrf_token: csrfToken(),
        }),
      })
      if (!isHelpFeedbackRetentionPreview(response?.data, days, result.policy.revision)) {
        // A newer revision means this page is showing an old policy.
        throw Object.assign(new Error('stale'), { status: 409 })
      }
      setPreview(response.data)
      setStep('confirming')
    } catch (error) {
      feedback.error(helpFeedbackRetentionError(error))
      if (error.status === 409) reload()
      else resetConfirmation()
    }
  }

  async function confirm() {
    if (step !== 'confirming' || !password) return
    feedback.clear()
    setStep('submitting')
    try {
      const response = await requestJson(retentionPath, {
        method: 'POST',
        body: new URLSearchParams({
          retention_days: String(preview.requested_days),
          expected_revision: String(preview.revision),
          mutation_id: mutationId.current,
          preview_receipt: preview.preview_receipt,
          password,
          csrf_token: csrfToken(),
        }),
      })
      if (!isHelpFeedbackRetentionPolicy(response?.data)) {
        throw new Error('The retention policy response is invalid.')
      }
      setResult({ state: 'ready', policy: response.data })
      setValue(String(response.data.pending_days ?? response.data.active_days))
      feedback.success(!response.data.changed
        ? 'The retention policy did not need to change.'
        : response.data.pending_days === null
          ? 'The retention policy is active.'
          : `The change is scheduled for ${dateTime.format(new Date(response.data.pending_effective_at))}.`)
      resetConfirmation()
    } catch (error) {
      feedback.error(helpFeedbackRetentionError(error))
      if (error.status === 409) reload()
      else setStep('confirming')
    } finally {
      setPassword('')
    }
  }

  if (result.state === 'loading') {
    return (
      <p className="m-0" role="status" aria-busy="true">
        Loading report retention policy…
      </p>
    )
  }

  if (result.state === 'unavailable') {
    return (
      <div className="space-y-3">
        <p className="m-0" role="alert">Report retention is unavailable right now.</p>
        <Button type="button" variant="outline" className={secondaryClass} onClick={reload}>
          Try again
        </Button>
      </div>
    )
  }

  const { policy } = result
  const days = parseHelpFeedbackRetentionDays(value)
  const scheduled = policy.pending_days !== null
  const confirming = step === 'confirming' || step === 'submitting'
  const busy = step === 'previewing' || step === 'submitting'

  return (
    <form
      className="audit-retention-form"
      noValidate
      onSubmit={(event) => {
        event.preventDefault()
        if (confirming) confirm()
        else if (days !== null) requestPreview(days)
      }}
    >
      <dl className="audit-retention-policy gap-2">
        <div className="audit-retention-policy__row">
          <dt>Current period</dt>
          <dd>{`${policy.active_days} days`}</dd>
        </div>
        {scheduled && (
          <div className="audit-retention-policy__row">
            <dt>Scheduled period</dt>
            <dd>
              {`${policy.pending_days} days from ${dateTime.format(new Date(policy.pending_effective_at))}`}
            </dd>
          </div>
        )}
      </dl>

      <Separator aria-hidden="true" className="settings-section-separator" />

      <div className="audit-retention-form-row">
        <div className="audit-retention-form-details">
          <Label htmlFor="report-retention-days">New period</Label>
          <p id="report-retention-days-help" className="m-0">
            {`Enter a whole number from ${bounds.min} through ${bounds.max} days.`}
          </p>
        </div>
        <div className="audit-retention-form-control">
          <div className="audit-retention-input-row">
            <Input
              id="report-retention-days"
              type="number"
              min={bounds.min}
              max={bounds.max}
              step="1"
              inputMode="numeric"
              required
              value={value}
              disabled={confirming || busy}
              aria-invalid={days === null ? 'true' : undefined}
              aria-describedby="report-retention-days-help"
              onChange={(event) => {
                setValue(event.target.value)
                feedback.clear()
              }}
              className="audit-retention-input min-h-11 max-w-48"
            />
            <span aria-hidden="true">days</span>
          </div>
        </div>
      </div>

      {confirming ? (
        <section
          className="audit-retention-confirmation space-y-4"
          aria-labelledby="report-retention-confirmation-title"
        >
          <h4 id="report-retention-confirmation-title" className="m-0">
            Confirm this change
          </h4>
          <div className="audit-retention-preview">
            <p className="m-0">
              {preview.requested_days < policy.active_days
                ? `The ${preview.requested_days}-day period starts after a seven-day grace period, on ${dateTime.format(new Date(preview.effective_at))}.`
                : `The ${preview.requested_days}-day period applies immediately${scheduled ? ' and replaces the scheduled change' : ''}. Deleted reports are not restored.`}
            </p>
            <p className="m-0">{describeRetentionImpact(preview)}</p>
          </div>
          <div className="audit-retention-form-row">
            <div className="audit-retention-form-details">
              <Label htmlFor="report-retention-password">Confirm your password</Label>
              <p id="report-retention-password-help" className="m-0">
                Enter your current Super Admin password to continue.
              </p>
            </div>
            <div className="audit-retention-form-control">
              <Input
                ref={passwordInput}
                id="report-retention-password"
                type="password"
                autoComplete="current-password"
                required
                value={password}
                disabled={busy}
                onChange={(event) => setPassword(event.target.value)}
                aria-describedby="report-retention-password-help"
                className="audit-retention-input min-h-11 max-w-96"
              />
            </div>
          </div>
          <div className="audit-retention-actions">
            <Button
              type="button"
              variant="outline"
              className={secondaryClass}
              disabled={busy}
              onClick={() => {
                resetConfirmation()
                feedback.clear()
              }}
            >
              Edit period
            </Button>
            <Button type="submit" className={primaryClass} disabled={busy || !password}>
              {step === 'submitting' ? 'Saving policy…' : 'Confirm change'}
            </Button>
          </div>
        </section>
      ) : (
        <div className="audit-retention-actions audit-retention-actions--review">
          {scheduled && (
            <Button
              type="button"
              variant="outline"
              className={secondaryClass}
              disabled={busy}
              onClick={() => {
                setValue(String(policy.active_days))
                requestPreview(policy.active_days)
              }}
            >
              Cancel scheduled change
            </Button>
          )}
          <Button
            type="submit"
            className={primaryClass}
            disabled={busy || days === null || days === (policy.pending_days ?? policy.active_days)}
          >
            {step === 'previewing' ? 'Preparing impact preview…' : 'Preview change'}
          </Button>
        </div>
      )}
    </form>
  )
}
