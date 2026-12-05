import { useState } from 'react'
import { ArrowLeft, Search } from 'lucide-react'
import { Button } from '../../components/ui/button.jsx'
import { Input } from '../../components/ui/input.jsx'
import { formatDate } from '../../features/shared/enrollment.js'
import { requestJson } from '../../lib/api.js'
import DocumentUploads from './DocumentUploads.jsx'
import { EmailVerification } from './Enrollment.jsx'
import './PublicNotice.css'
import './Enrollment.css'

export function FollowUpResults({ applications, assisted = false, busy = false, onSelect }) {
  if (applications.length === 0) {
    return (
      <p role="status">
        {assisted
          ? 'No application matches this name and date of birth.'
          : 'No application is waiting for documents under this email.'}
      </p>
    )
  }
  return (
    <ul className="enrollment-results" aria-label="Applications">
      {applications.map((application) => (
        <li key={application.reference}>
          <div>
            <strong>{application.child_name}</strong>
            <span>
              {assisted
                ? `Guardian: ${application.guardian_name}`
                : `Born ${formatDate(application.birth_date)}`}
            </span>
            <span>
              {application.missing_documents > 0
                ? `${application.missing_documents} missing`
                : 'Nothing missing'}
            </span>
          </div>
          <Button
            type="button"
            variant="ghost"
            className="enrollment__submit"
            disabled={busy}
            onClick={() => onSelect(application.reference)}
          >
            Select<span className="sr-only"> {application.child_name}</span>
          </Button>
        </li>
      ))}
    </ul>
  )
}

// Sends missing documents for an application already received. The guardian proves their
// email first; a Teacher searches by name and birth date for a guardian who is present.
export default function EnrollmentFollowUp({ assisted = false }) {
  const [verified, setVerified] = useState(assisted)
  const [childName, setChildName] = useState('')
  const [birthDate, setBirthDate] = useState('')
  const [applications, setApplications] = useState(null)
  const [found, setFound] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function post(path, body) {
    setError('')
    setBusy(true)
    try {
      const { data } = await requestJson(
        `/api/${assisted ? 'teacher' : 'public'}/enrollment/${path}`,
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRF-Token': document.querySelector('meta[name="csrf-token"]')?.content ?? '',
          },
          body: JSON.stringify(body),
        },
      )
      return data
    } catch (failure) {
      if (!assisted && failure.status === 401) {
        setVerified(false)
        setApplications(null)
        setFound(null)
      }
      setError(failure.status === 429
        ? 'Too many tries. Wait a while, then try again.'
        : failure.status ? failure.message : 'Something went wrong. Try again.')
      return null
    } finally {
      setBusy(false)
    }
  }

  async function open(reference) {
    const data = await post('follow-up', {
      reference,
      ...(assisted && { birth_date: birthDate }),
    })
    if (data) setFound(data)
  }

  // A guardian with one application goes straight to it. A Teacher always confirms the child.
  async function list(openOnly = true) {
    setFound(null)
    setApplications(null)
    const data = await post(
      'follow-up/list',
      assisted ? { child_name: childName.trim(), birth_date: birthDate } : {},
    )
    if (!data) return
    setApplications(data.applications)
    if (!assisted && openOnly && data.applications.length === 1) {
      await open(data.applications[0].reference)
    }
  }

  // Old results must not outlive the search that made them.
  const edit = (setter) => (event) => {
    setter(event.target.value)
    setApplications(null)
    setFound(null)
    setError('')
  }

  return (
    <main className="public-notice public-notice--enroll">
      <div className="enrollment__topbar">
        <img src="/static/icare_logo2.png" alt="ICARE" className="public-notice__logo" />
        <a className="enrollment__back" href={assisted ? '/teacher/enrollment' : '/enroll'}>
          <ArrowLeft aria-hidden="true" />
          {assisted ? 'Back to Teacher Portal' : 'Back to Enrollment'}
        </a>
      </div>
      <article className="public-notice__card enrollment enrollment--follow-up" aria-labelledby="follow-up-heading">
        <h1 id="follow-up-heading">Send missing documents</h1>
        {!verified && (
          <EmailVerification
            followUp
            onClosed={() => setError('There is no application waiting for documents right now.')}
            onVerified={() => {
              setVerified(true)
              list()
            }}
          />
        )}
        {assisted && (
          <form
            className="enrollment__form"
            onSubmit={(event) => {
              event.preventDefault()
              list()
            }}
          >
            <label htmlFor="follow-up-child-name">Child’s name</label>
            <Input
              id="follow-up-child-name"
              required
              minLength={2}
              maxLength={100}
              autoComplete="off"
              disabled={busy}
              value={childName}
              onChange={edit(setChildName)}
            />
            <label htmlFor="follow-up-birth-date">Child’s date of birth</label>
            <Input
              id="follow-up-birth-date"
              type="date"
              required
              disabled={busy}
              value={birthDate}
              onChange={edit(setBirthDate)}
            />
            <Button type="submit" variant="ghost" className="enrollment__submit" disabled={busy}>
              <Search aria-hidden="true" />
              Find application
            </Button>
          </form>
        )}
        {busy && <p role="status">Loading.</p>}
        {error && <p className="enrollment__error" role="alert">{error}</p>}
        {verified && !assisted && !applications && !busy && error && (
          <Button type="button" variant="ghost" className="enrollment__submit" onClick={() => list()}>
            Try again
          </Button>
        )}
        {applications && !found && (
          <FollowUpResults
            applications={applications}
            assisted={assisted}
            busy={busy}
            onSelect={open}
          />
        )}
        {found && (
          <section aria-labelledby="follow-up-child">
            {applications?.length > 1 && (
              <button type="button" className="enrollment__change" disabled={busy} onClick={() => list(false)}>
                Choose another child
              </button>
            )}
            <h2 id="follow-up-child">{found.child_name}</h2>
            <p>Reference number: <strong>{found.reference}</strong></p>
            {found.documents.length === 0
              ? <p>No documents are needed for this application.</p>
              : <DocumentUploads key={found.reference} initial={found.documents} assisted={assisted} />}
          </section>
        )}
      </article>
    </main>
  )
}
