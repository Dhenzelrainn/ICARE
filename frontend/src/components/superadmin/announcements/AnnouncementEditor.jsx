import { useState } from 'react'
import { Paperclip } from 'lucide-react'
import { Button } from '../../ui/button.jsx'
import { Card, CardContent } from '../../ui/card.jsx'
import { Checkbox } from '../../ui/checkbox.jsx'
import { Input } from '../../ui/input.jsx'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../../ui/select.jsx'
import { Textarea } from '../../ui/textarea.jsx'
import { requestJson } from '../../../lib/api.js'
import { toManilaDateTimeLocal } from '../../../features/shared/announcementPresentation.js'
import { validateAttachmentSelection } from '../../../features/superadmin/announcements/announcementFormRules.js'

function readCsrfToken() {
  return typeof document === 'undefined'
    ? ''
    : document.querySelector('meta[name="csrf-token"]')?.content ?? ''
}

export function AnnouncementEditor({ announcement = null, onCancel, onSaved }) {
  const isEditing = Boolean(announcement)
  const isPublished = announcement?.status === 'published'
  const idPrefix = `announcement-${announcement?.id ?? 'new'}`
  const [title, setTitle] = useState(announcement?.title ?? '')
  const [body, setBody] = useState(announcement?.body ?? '')
  const [publishOption, setPublishOption] = useState(() => {
    if (announcement?.status === 'scheduled') return 'scheduled'
    if (announcement?.status === 'published') return 'publish_now'
    return 'draft'
  })
  const [scheduledAt, setScheduledAt] = useState(
    toManilaDateTimeLocal(announcement?.scheduled_at),
  )
  const [expirationEnabled, setExpirationEnabled] = useState(
    Boolean(announcement?.expires_at),
  )
  const [expiresAt, setExpiresAt] = useState(
    toManilaDateTimeLocal(announcement?.expires_at),
  )
  const [attachmentError, setAttachmentError] = useState('')
  const [requestError, setRequestError] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const nowInManila = toManilaDateTimeLocal(new Date().toISOString())
  const expirationMinimum = publishOption === 'scheduled'
    ? scheduledAt
    : publishOption === 'publish_now' || isPublished
      ? nowInManila
      : undefined

  async function submit(event) {
    event.preventDefault()
    if (submitting || attachmentError) return
    setSubmitting(true)
    setRequestError('')
    const csrf = readCsrfToken()

    try {
      let response
      if (isEditing) {
        const fields = new URLSearchParams({
          title,
          body,
          publish_option: isPublished ? 'publish_now' : publishOption,
          scheduled_at: scheduledAt,
          expires_at: expirationEnabled ? expiresAt : '',
          expiration_enabled: expirationEnabled ? 'true' : 'false',
          csrf_token: csrf,
        })
        response = await requestJson(
          `/api/superadmin/announcements/${announcement.id}`,
          { method: 'PATCH', body: fields },
        )
      } else {
        const fields = new FormData(event.currentTarget)
        fields.set('csrf_token', csrf)
        const attachmentInput = event.currentTarget.elements.namedItem(
          'attachments',
        )
        if (attachmentInput) {
          fields.delete('attachments')
          for (const file of attachmentInput.files) {
            if (file.name) fields.append('attachments', file)
          }
        }
        response = await requestJson('/api/superadmin/announcements', {
          method: 'POST',
          body: fields,
        })
      }

      onSaved(response.data)
    } catch (error) {
      setRequestError(error.message || 'The announcement could not be saved.')
      setSubmitting(false)
    }
  }

  return (
    <Card className="announcement-editor">
      <CardContent>
        <div className="announcement-editor__heading">
          <h2>{isEditing ? 'Edit announcement' : 'New announcement'}</h2>
          <p>
            All active roles can read announcements once they’re published.
          </p>
        </div>

        <form className="announcement-editor__form" onSubmit={submit}>
          <input type="hidden" name="csrf_token" value={readCsrfToken()} />
          <input type="hidden" name="publish_option" value={isPublished ? 'publish_now' : publishOption} />
          <input
            type="hidden"
            name="expiration_enabled"
            value={expirationEnabled ? 'true' : 'false'}
          />

          <div className="announcement-editor__field">
            <label htmlFor={`${idPrefix}-title`}>Title</label>
            <Input
              id={`${idPrefix}-title`}
              name="title"
              type="text"
              required
              maxLength={160}
              autoComplete="off"
              value={title}
              onChange={(event) => setTitle(event.target.value)}
            />
            <span className="announcement-editor__help">
              Up to 160 characters.
            </span>
          </div>

          <div className="announcement-editor__field">
            <label htmlFor={`${idPrefix}-body`}>Message</label>
            <Textarea
              id={`${idPrefix}-body`}
              name="body"
              required
              maxLength={10_000}
              rows={7}
              value={body}
              onChange={(event) => setBody(event.target.value)}
            />
            <span className="announcement-editor__help">
              Plain text, up to 10,000 characters.
            </span>
          </div>

          {isPublished ? (
            <div className="announcement-editor__published-note">
              This announcement is published. Changes will appear to readers
              immediately.
            </div>
          ) : (
            <div className="announcement-editor__field">
              <label htmlFor={`${idPrefix}-publish-option`}>Publish</label>
              <Select value={publishOption} onValueChange={setPublishOption}>
                <SelectTrigger
                  id={`${idPrefix}-publish-option`}
                  className="announcement-editor__select"
                  aria-label="Publish option"
                >
                  <SelectValue>
                    {publishOption === 'draft'
                      ? 'Save as draft'
                      : publishOption === 'scheduled'
                        ? 'Schedule'
                        : 'Publish now'}
                  </SelectValue>
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="draft">Save as draft</SelectItem>
                  <SelectItem value="scheduled">Schedule</SelectItem>
                  <SelectItem value="publish_now">Publish now</SelectItem>
                </SelectContent>
              </Select>
            </div>
          )}

          {!isPublished && publishOption === 'scheduled' && (
            <div className="announcement-editor__field">
              <label htmlFor={`${idPrefix}-scheduled-at`}>
                Publish date and time
              </label>
              <Input
                id={`${idPrefix}-scheduled-at`}
                name="scheduled_at"
                type="datetime-local"
                min={nowInManila}
                required
                value={scheduledAt}
                onChange={(event) => setScheduledAt(event.target.value)}
              />
              <span className="announcement-editor__help">
                Philippine time (Asia/Manila).
              </span>
            </div>
          )}

          {!isPublished && publishOption !== 'scheduled' && (
            <input type="hidden" name="scheduled_at" value="" />
          )}
          {isPublished && (
            <input type="hidden" name="scheduled_at" value="" />
          )}

          <div className="announcement-editor__expiration">
            <label
              className="announcement-editor__checkbox"
              htmlFor={`${idPrefix}-expiration-enabled`}
            >
              <Checkbox
                id={`${idPrefix}-expiration-enabled`}
                checked={expirationEnabled}
                onCheckedChange={(checked) => {
                  setExpirationEnabled(checked === true)
                }}
              />
              <span>Set an expiration time</span>
            </label>
            {expirationEnabled && (
              <div className="announcement-editor__field">
                <label htmlFor={`${idPrefix}-expires-at`}>
                  Expiration date and time
                </label>
                <Input
                  id={`${idPrefix}-expires-at`}
                  name="expires_at"
                  type="datetime-local"
                  min={expirationMinimum}
                  required
                  value={expiresAt}
                  onChange={(event) => setExpiresAt(event.target.value)}
                />
                <span className="announcement-editor__help">
                  Optional. Leave expiration off to keep the announcement
                  published until it is archived.
                </span>
              </div>
            )}
            {!expirationEnabled && (
              <input type="hidden" name="expires_at" value="" />
            )}
          </div>

          {!isEditing ? (
            <div className="announcement-editor__field">
              <label htmlFor={`${idPrefix}-attachments`}>Attachments</label>
              <div className="announcement-editor__file-input">
                <Paperclip aria-hidden="true" size={20} />
                <Input
                  id={`${idPrefix}-attachments`}
                  name="attachments"
                  type="file"
                  multiple
                  accept=".jpg,.jpeg,.png,.webp,.pdf,image/jpeg,image/png,image/webp,application/pdf"
                  aria-describedby={`${idPrefix}-attachment-help`}
                  onChange={(event) => {
                    setAttachmentError(
                      validateAttachmentSelection(
                        Array.from(event.currentTarget.files ?? []),
                      ),
                    )
                  }}
                />
              </div>
              <span
                id={`${idPrefix}-attachment-help`}
                className="announcement-editor__help"
              >
                JPG, PNG, WebP, or PDF. Up to five files, 10 MiB each and 50 MiB
                total.
              </span>
              {attachmentError && (
                <span className="announcement-editor__error" role="alert">
                  {attachmentError}
                </span>
              )}
            </div>
          ) : (
            <p className="announcement-editor__help">
              Attachments can’t be changed after an announcement is created.
            </p>
          )}

          {requestError && (
            <p className="announcement-editor__error" role="alert">
              {requestError}
            </p>
          )}

          <div className="announcement-editor__actions">
            <Button
              type="button"
              variant="outline"
              className="min-h-11"
              disabled={submitting}
              onClick={onCancel}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              className="min-h-11 announcement-primary-action"
              disabled={submitting || Boolean(attachmentError)}
            >
              {submitting
                ? 'Saving…'
                : isEditing ? 'Save changes' : 'Save announcement'}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  )
}
