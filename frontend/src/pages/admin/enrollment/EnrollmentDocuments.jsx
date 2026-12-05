import { useState } from 'react'
import { Button } from '../../../components/ui/button.jsx'
import { Input } from '../../../components/ui/input.jsx'
import { requestJson } from '../../../lib/api.js'

const states = {
  accepted: ['Accepted', 'success'],
  uploaded: ['Waiting for review', 'info'],
  missing: ['Missing', 'warning'],
  returned: ['Returned', 'error'],
}

function DocumentItem({ item, open, busy, onReview }) {
  const [reason, setReason] = useState('')
  const reasonId = `return-${item.code}`
  return (
    <li>
      <div className="enrollment-review-title">
        <h4>{item.label}</h4>
        <span className={`enrollment-status enrollment-status--${states[item.state][1]}`}>
          {states[item.state][0]}
        </span>
      </div>
      {item.state === 'returned' && <p>Reason: {item.reason}</p>}
      {item.files.length > 0 && (
        <p className="enrollment-review-files">
          {item.files.map((file, index) => (
            <a key={file.id} href={`/api/admin/enrollment/documents/${file.id}`} target="_blank" rel="noreferrer">
              {file.mime_type === 'application/pdf' ? 'Download' : 'View'} file {index + 1}
              <span className="sr-only"> of {item.label}</span>
            </a>
          ))}
        </p>
      )}
      {open && item.files.length > 0 && (
        <div className="enrollment-review-actions">
          {item.state !== 'accepted' && (
            <Button type="button" variant="ghost" className="enrollment-settings__secondary" disabled={busy} onClick={() => onReview(item.code, 'accept', '')}>
              Accept<span className="sr-only"> {item.label}</span>
            </Button>
          )}
          {/* Returning is the exception, so its field stays folded until asked for. */}
          <details className="enrollment-return">
            <summary className="enrollment-settings__secondary">
              Return file<span className="sr-only"> for {item.label}</span>
            </summary>
            <form
              onSubmit={(event) => {
                event.preventDefault()
                if (reason.trim()) onReview(item.code, 'return', reason.trim())
              }}
            >
              <label htmlFor={reasonId}>Reason to return</label>
              <Input id={reasonId} required maxLength={500} value={reason} onChange={(event) => setReason(event.target.value)} />
              <Button type="submit" variant="ghost" className="enrollment-settings__secondary" disabled={busy}>
                Return<span className="sr-only"> {item.label}</span>
              </Button>
            </form>
          </details>
        </div>
      )}
    </li>
  )
}

export default function EnrollmentDocuments({ application, onReviewed }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const documents = application.documents ?? []

  async function review(code, decision, reason) {
    setBusy(true)
    setError('')
    try {
      await requestJson(`/api/admin/enrollment/applications/${application.id}/documents`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRF-Token': document.querySelector('meta[name="csrf-token"]')?.content ?? '',
        },
        body: JSON.stringify({ code, decision, reason }),
      })
      onReviewed('')
    } catch (failure) {
      const message = failure.status ? failure.message : 'The review was not saved. Try again.'
      if (failure.status === 409) return onReviewed(message)
      setError(message)
      setBusy(false)
    }
  }

  return (
    <section className="enrollment-detail__card">
      <div className="enrollment-review-title">
        <h3>Documents</h3>
        {documents.length > 0 && (
          <span className="enrollment-review-count">
            {documents.filter((item) => item.state === 'accepted').length} of {documents.length} accepted
          </span>
        )}
      </div>
      {documents.length === 0 && <p>No documents are needed for this application.</p>}
      {documents.length > 0 && (
        <>
          <p>Returning a file sends no email. Tell the guardian in person or by phone.</p>
          <ul className="enrollment-review-documents">
            {documents.map((item) => (
              <DocumentItem
                key={item.code}
                item={item}
                open={application.status === 'Pending Review'}
                busy={busy}
                onReview={review}
              />
            ))}
          </ul>
        </>
      )}
      {error && <p className="enrollment-settings__error" role="alert">{error}</p>}
    </section>
  )
}
