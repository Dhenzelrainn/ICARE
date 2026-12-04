import { useEffect, useRef, useState } from 'react'
import { Alert, AlertDescription, AlertTitle } from '../components/ui/alert.jsx'
import { Badge } from '../components/ui/badge.jsx'
import { Button } from '../components/ui/button.jsx'
import { Input } from '../components/ui/input.jsx'
import { Label } from '../components/ui/label.jsx'
import { Textarea } from '../components/ui/textarea.jsx'
import { PrivacyNoticeText } from '../components/PrivacyNoticeText.jsx'
import {
  bodyLength,
  formatPublishedAt,
  isNoticeState,
  needsReload,
  privacyNoticeFields,
  privacyNoticeSaveError,
  unsavedNotice,
  validateBody,
  warnBeforeLeaving,
} from '../features/privacyNotice.js'
import { requestJson } from '../lib/api.js'
import { PrivacyNoticeHistory } from './PrivacyNoticeHistory.jsx'

const noticePath = '/api/superadmin/settings/privacy-notice'
const primary = 'audit-retention-primary-action min-h-11 cursor-pointer'
const secondary = 'audit-retention-secondary-action min-h-11 cursor-pointer'
const savedText = (data) => data?.draft_body ?? data?.published?.body ?? ''

function statusOf(data) {
  if (data.draft_body !== null) return { state: 'scheduled', label: 'Draft saved' }
  if (data.published) return { state: 'active', label: 'Published' }
  return { state: 'off', label: 'Not published' }
}

if (typeof window !== 'undefined') {
  window.addEventListener('beforeunload', warnBeforeLeaving)
}

export function PrivacyNoticeSettings({ initialResult }) {
  const [loadRevision, setLoadRevision] = useState(0)
  const [result, setResult] = useState(initialResult ?? { state: 'loading', data: null })
  const [body, setBody] = useState(
    () => unsavedNotice.text ?? savedText(initialResult?.data),
  )
  const [previewing, setPreviewing] = useState(false)
  const [confirming, setConfirming] = useState(false)
  const [busy, setBusy] = useState(false)
  const [password, setPassword] = useState('')
  const [requestError, setRequestError] = useState('')
  const [successMessage, setSuccessMessage] = useState('')
  const mutationId = useRef(null)
  const passwordInput = useRef(null)
  // Neither a failed save nor a section switch may replace what was typed.
  const keepText = useRef(unsavedNotice.text !== null)

  useEffect(() => {
    const controller = new AbortController()
    requestJson(noticePath, { signal: controller.signal })
      .then((response) => {
        if (!isNoticeState(response?.data)) {
          throw new Error('The Privacy Notice response is invalid.')
        }
        setResult({ state: 'ready', data: response.data })
        if (!keepText.current) setBody(savedText(response.data))
      })
      .catch(() => {
        if (!controller.signal.aborted) setResult({ state: 'unavailable', data: null })
      })
    return () => controller.abort()
  }, [loadRevision])

  useEffect(() => {
    if (confirming) passwordInput.current?.focus()
  }, [confirming])

  useEffect(() => {
    if (result.state !== 'ready') return
    unsavedNotice.text = body !== savedText(result.data) ? body : null
  }, [body, result])

  function reload(keep) {
    keepText.current = keep
    setResult({ state: 'loading', data: null })
    setLoadRevision((value) => value + 1)
  }

  function leaveConfirmation() {
    setConfirming(false)
    setPassword('')
    mutationId.current = null
  }

  function edit(value) {
    mutationId.current = null
    setSuccessMessage('')
    setRequestError('')
    setBody(value)
  }

  function newMutationId() {
    mutationId.current ??= globalThis.crypto?.randomUUID?.() ?? null
    if (!mutationId.current) {
      setRequestError('A secure change identifier could not be created. Reload the page and try again.')
    }
    return mutationId.current
  }

  async function send(action) {
    const csrf = document.querySelector('meta[name="csrf-token"]')?.content ?? ''
    if (!csrf) {
      setRequestError('Your session could not be verified. Reload the page and try again.')
      return
    }
    if (!newMutationId()) return
    setBusy(true)
    setRequestError('')
    setSuccessMessage('')
    try {
      const response = await requestJson(`${noticePath}/${action}`, {
        method: 'POST',
        body: new URLSearchParams(privacyNoticeFields({
          action,
          body,
          revision: result.data.revision,
          mutationId: mutationId.current,
          password,
          csrf,
        })),
      })
      if (!Number.isSafeInteger(response?.data?.revision)) {
        throw new Error('The Privacy Notice response is invalid.')
      }
      if (action === 'publish') setSuccessMessage('The Privacy Notice is published.')
      else setSuccessMessage(response.data.changed ? 'The draft is saved.' : 'There were no changes to save.')
      leaveConfirmation()
      reload(false)
    } catch (error) {
      setRequestError(error.status === 409
        ? `${privacyNoticeSaveError(error)} Your text is kept below; Discard changes shows the saved one.`
        : privacyNoticeSaveError(error))
      if (needsReload(error)) {
        leaveConfirmation()
        reload(true)
      }
    } finally {
      setBusy(false)
      setPassword('')
    }
  }

  function reviewPublish() {
    mutationId.current = null
    setSuccessMessage('')
    setRequestError('')
    setConfirming(true)
  }

  const data = result.data
  const dirty = data ? body !== savedText(data) : false
  const invalid = validateBody(body)
  const canPublish = data?.draft_body != null && !dirty

  return (
    <div className="settings-operations">
      {successMessage && (
        <p className="audit-retention-notice audit-retention-notice--success" role="status">
          {successMessage}
        </p>
      )}
      {requestError && (
        <p className="audit-retention-notice audit-retention-notice--error" role="alert">
          {requestError}
        </p>
      )}

      {result.state === 'loading' && (
        <p className="m-0" role="status" aria-busy="true">Loading the Privacy Notice…</p>
      )}

      {result.state === 'unavailable' && (
        <Alert className="settings-general-error border-[var(--color-danger)] bg-[var(--color-error-surface)] text-[var(--color-danger)]">
          <div className="settings-general-error__content">
            <AlertTitle>Privacy Notice is unavailable</AlertTitle>
            <AlertDescription className="text-[var(--color-danger)]">
              The draft and publication could not be loaded. Try again.
            </AlertDescription>
            <Button type="button" variant="outline" className={secondary} onClick={() => reload(keepText.current)}>
              Try again
            </Button>
          </div>
        </Alert>
      )}

      {result.state === 'ready' && (
        <>
          <div className="settings-operations__status">
            <Badge variant="outline" className="settings-status" data-state={statusOf(data).state}>
              {statusOf(data).label}
            </Badge>
            <p className="m-0">
              {data.published
                ? `Version ${data.published.version} published ${formatPublishedAt(data.published.published_at)}`
                : 'Nothing is public yet.'}
            </p>
          </div>

          <div className="audit-retention-form-details">
            <Label htmlFor="privacy-notice-body">Notice text</Label>
            <Textarea
              id="privacy-notice-body"
              value={body}
              disabled={confirming || busy}
              aria-invalid={dirty && invalid ? 'true' : undefined}
              aria-describedby="privacy-notice-help"
              onChange={(event) => edit(event.target.value)}
              className="audit-retention-input privacy-notice-editor"
            />
            <p id="privacy-notice-help" className="m-0 settings-operations__help">
              Plain text only. {bodyLength(body).toLocaleString('en-US')} / 20,000 characters.
            </p>
            {dirty && invalid && (
              <p className="m-0 audit-retention-field__error" role="alert">{invalid}</p>
            )}
          </div>

          {previewing && (
            <section id="privacy-notice-preview" className="privacy-notice-preview" aria-label="Preview">
              <strong>Privacy Notice</strong>
              <PrivacyNoticeText body={body} />
            </section>
          )}

          {!canPublish && (
            <p className="m-0 settings-operations__help">Save a draft before publishing.</p>
          )}

          {confirming ? (
            <form
              className="audit-retention-confirmation settings-operations__confirm"
              onSubmit={(event) => {
                event.preventDefault()
                if (password && !busy) send('publish')
              }}
            >
              <h4 className="m-0">Publish this draft</h4>
              <p className="m-0">This replaces the public notice that everyone can read.</p>
              <div className="audit-retention-form-details">
                <Label htmlFor="privacy-notice-password">Confirm your password</Label>
                <Input
                  ref={passwordInput}
                  id="privacy-notice-password"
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
                  {busy ? 'Publishing…' : 'Confirm and publish'}
                </Button>
              </div>
            </form>
          ) : (
            <div className="audit-retention-actions audit-retention-actions--review">
              <Button
                type="button"
                variant="outline"
                className={secondary}
                aria-expanded={previewing}
                aria-controls="privacy-notice-preview"
                onClick={() => setPreviewing(!previewing)}
              >
                {previewing ? 'Hide preview' : 'Show preview'}
              </Button>
              {dirty && (
                <Button type="button" variant="outline" className={secondary} disabled={busy} onClick={() => edit(savedText(data))}>
                  Discard changes
                </Button>
              )}
              {canPublish ? (
                <Button type="button" className={primary} disabled={busy} onClick={reviewPublish}>
                  Publish
                </Button>
              ) : (
                <Button type="button" className={primary} disabled={busy || !dirty || invalid !== ''} onClick={() => send('draft')}>
                  Save draft
                </Button>
              )}
            </div>
          )}

          <PrivacyNoticeHistory key={data.published?.version ?? 0} path={noticePath} />
        </>
      )}
    </div>
  )
}
