import { useEffect, useRef, useState } from 'react'
import { SettingsSectionLayout } from '../components/SettingsSectionLayout.jsx'
import { Alert, AlertDescription, AlertTitle } from '../components/ui/alert.jsx'
import { Button } from '../components/ui/button.jsx'
import { Input } from '../components/ui/input.jsx'
import { Label } from '../components/ui/label.jsx'
import { Separator } from '../components/ui/separator.jsx'
import {
  isSecurityPolicy,
  securityFields,
  securitySaveError,
  validateSecurityValues,
} from '../features/securityPolicy.js'
import { requestJson } from '../lib/api.js'

const securityPath = '/api/superadmin/settings/security'
const securityGroups = [
  {
    id: 'sessions',
    title: 'Sessions',
    description: 'How long a signed-in session lasts for every account.',
  },
  {
    id: 'sign-ins',
    title: 'Failed sign-ins',
    description: 'When repeated wrong passwords lock a username.',
  },
]

function toValues(policy) {
  return Object.fromEntries(
    securityFields.map(({ name }) => [name, String(policy[name])]),
  )
}

export function SecurityAccessSettingsSection() {
  const [loadRevision, setLoadRevision] = useState(0)
  const [result, setResult] = useState({ state: 'loading', policy: null })
  const [values, setValues] = useState({})
  const [step, setStep] = useState('editing')
  const [password, setPassword] = useState('')
  const [requestError, setRequestError] = useState('')
  const [successMessage, setSuccessMessage] = useState('')
  const mutationId = useRef(null)
  const passwordInput = useRef(null)

  useEffect(() => {
    const controller = new AbortController()
    requestJson(securityPath, { signal: controller.signal })
      .then((response) => {
        if (!isSecurityPolicy(response?.data)) {
          throw new Error('The security policy response is invalid.')
        }
        setResult({ state: 'ready', policy: response.data })
        setValues(toValues(response.data))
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

  function reload() {
    setStep('editing')
    setPassword('')
    setResult({ state: 'loading', policy: null })
    setLoadRevision((value) => value + 1)
  }

  function cancel() {
    setStep('editing')
    setPassword('')
    setRequestError('')
    mutationId.current = null
  }

  async function submit(event) {
    event.preventDefault()
    if (step === 'editing') {
      setSuccessMessage('')
      setRequestError('')
      mutationId.current = globalThis.crypto?.randomUUID?.() ?? null
      if (!mutationId.current) {
        setRequestError('A secure change identifier could not be created. Reload the page and try again.')
        return
      }
      setStep('confirming')
      return
    }
    if (step !== 'confirming' || !password) return

    const csrf = document.querySelector('meta[name="csrf-token"]')?.content ?? ''
    if (!csrf) {
      setRequestError('Your session could not be verified. Reload the page and try again.')
      return
    }

    setRequestError('')
    setStep('submitting')
    try {
      const response = await requestJson(securityPath, {
        method: 'POST',
        body: new URLSearchParams({
          ...values,
          expected_revision: String(result.policy.revision),
          mutation_id: mutationId.current,
          password,
          csrf_token: csrf,
        }),
      })
      if (!isSecurityPolicy(response?.data)) {
        throw new Error('The security policy response is invalid.')
      }
      setResult({ state: 'ready', policy: response.data })
      setValues(toValues(response.data))
      setSuccessMessage('The security policy is saved.')
      setStep('editing')
      mutationId.current = null
    } catch (error) {
      setRequestError(securitySaveError(error))
      if (error.status === 409) {
        mutationId.current = null
        reload()
      } else {
        setStep('confirming')
      }
    } finally {
      setPassword('')
    }
  }

  const policy = result.policy
  const errors = policy ? validateSecurityValues(values) : {}
  const unchanged = policy !== null && securityFields.every(
    ({ name }) => Number(values[name]) === policy[name],
  )
  const confirming = step !== 'editing'
  const busy = step === 'submitting'

  return (
    <section
      className="settings-content__section settings-security"
      id="security-access"
      aria-labelledby="security-access-title"
    >
      <header className="settings-content__heading">
        <h2 id="security-access-title">Security &amp; Access</h2>
        <p>Session and sign-in limits for every account.</p>
      </header>

      {successMessage && (
        <p className="settings-security__notice audit-retention-notice audit-retention-notice--success" role="status">
          {successMessage}
        </p>
      )}
      {requestError && (
        <p className="settings-security__notice audit-retention-notice audit-retention-notice--error" role="alert">
          {requestError}
        </p>
      )}

      {result.state === 'loading' && (
        <p className="m-0" role="status" aria-busy="true">
          Loading security settings…
        </p>
      )}

      {result.state === 'unavailable' && (
        <Alert className="settings-general-error border-[var(--color-danger)] bg-[var(--color-error-surface)] text-[var(--color-danger)]">
          <div className="settings-general-error__content">
            <AlertTitle>Security settings are unavailable</AlertTitle>
            <AlertDescription className="text-[var(--color-danger)]">
              The current limits could not be loaded. Try again.
            </AlertDescription>
            <Button
              type="button"
              variant="outline"
              className="audit-retention-secondary-action min-h-11 cursor-pointer"
              onClick={reload}
            >
              Try again
            </Button>
          </div>
        </Alert>
      )}

      {result.state === 'ready' && (
        <form noValidate onSubmit={submit}>
          <div className="settings-section-groups">
            {securityGroups.map((group) => (
              <SettingsSectionLayout key={group.id} {...group}>
                <div className="audit-retention-form">
                  {securityFields
                    .filter((field) => field.group === group.id)
                    .map(({ name, label, unit, min, max }, index) => (
                      <div className="audit-retention-policy__item" key={name}>
                        {index > 0 && (
                          <Separator aria-hidden="true" className="settings-section-separator" />
                        )}
                        <div className="audit-retention-form-row">
                          <div className="audit-retention-form-details">
                            <Label htmlFor={name}>{label}</Label>
                            <p id={`${name}-help`} className="m-0">
                              {`From ${min} to ${max}${unit && ` ${unit}`}.`}
                            </p>
                            {errors[name] && (
                              <p id={`${name}-error`} className="m-0 audit-retention-field__error" role="alert">
                                {errors[name]}
                              </p>
                            )}
                          </div>
                          <div className="audit-retention-form-control">
                            <div className="audit-retention-input-row settings-security__input">
                              <Input
                                id={name}
                                name={name}
                                type="number"
                                min={min}
                                max={max}
                                step="1"
                                inputMode="numeric"
                                required
                                disabled={confirming}
                                value={values[name]}
                                aria-invalid={errors[name] ? 'true' : undefined}
                                aria-describedby={errors[name] ? `${name}-help ${name}-error` : `${name}-help`}
                                onChange={(event) => {
                                  setSuccessMessage('')
                                  setValues({ ...values, [name]: event.target.value })
                                }}
                                className="audit-retention-input min-h-11"
                              />
                              <span aria-hidden="true">{unit}</span>
                            </div>
                          </div>
                        </div>
                      </div>
                    ))}
                </div>
              </SettingsSectionLayout>
            ))}
          </div>

          {confirming ? (
            <section
              className="settings-security__footer audit-retention-confirmation space-y-4"
              aria-labelledby="security-confirmation-title"
            >
              <h3 id="security-confirmation-title" className="m-0">Confirm this change</h3>
              <p className="m-0">Shorter limits can sign people out immediately.</p>
              <div className="audit-retention-form-details">
                <Label htmlFor="security-password">Confirm your password</Label>
                <Input
                  ref={passwordInput}
                  id="security-password"
                  name="password"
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
                <Button
                  type="button"
                  variant="outline"
                  className="audit-retention-secondary-action min-h-11 cursor-pointer"
                  disabled={busy}
                  onClick={cancel}
                >
                  Edit values
                </Button>
                <Button
                  type="submit"
                  className="audit-retention-primary-action min-h-11 cursor-pointer"
                  disabled={busy || !password}
                >
                  {busy ? 'Saving policy…' : 'Confirm change'}
                </Button>
              </div>
            </section>
          ) : (
            <div className="settings-security__footer audit-retention-actions audit-retention-actions--review">
              <Button
                type="submit"
                className="audit-retention-primary-action min-h-11 cursor-pointer"
                disabled={unchanged || Object.keys(errors).length > 0}
              >
                Save changes
              </Button>
            </div>
          )}
        </form>
      )}
    </section>
  )
}
