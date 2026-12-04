import { useEffect, useRef, useState } from 'react'
import { Mail, Phone, SquarePen, Trash2, UserRound } from 'lucide-react'
import { Alert, AlertDescription, AlertTitle } from '../../../components/ui/alert.jsx'
import { Avatar, AvatarFallback, AvatarImage } from '../../../components/ui/avatar.jsx'
import { Button } from '../../../components/ui/button.jsx'
import { Field, FieldDescription, FieldLabel } from '../../../components/ui/field.jsx'
import { Input } from '../../../components/ui/input.jsx'
import { toast } from '../../../components/ui/toast.jsx'
import {
  accountImageUrl,
  fullNameOf,
  getSuperAdminAccount,
  initialsOf,
  photoAccept,
  photoFileError,
  requestErrorMessage,
  saveSuperAdminAccount,
} from '../../../features/superadmin/account/superAdminAccount.js'
import { DeactivateCard, PasswordCard } from './AccountSecurity.jsx'
import './SuperAdminAccount.css'

const fields = [
  { name: 'first_name', id: 'account-first-name', label: 'First name', autoComplete: 'given-name', maxLength: 60, size: 'third' },
  { name: 'middle_name', id: 'account-middle-name', label: 'Middle name', autoComplete: 'additional-name', maxLength: 60, size: 'third' },
  { name: 'last_name', id: 'account-last-name', label: 'Last name', autoComplete: 'family-name', maxLength: 60, size: 'third' },
  { name: 'contact_number', id: 'account-contact-number', label: 'Contact number', type: 'tel', autoComplete: 'tel', maxLength: 32, size: 'half' },
  {
    name: 'contact_email',
    id: 'account-contact-email',
    label: 'Contact email',
    type: 'email',
    autoComplete: 'email',
    maxLength: 254,
    size: 'half',
    help: 'For contact only. It does not change how you sign in or recover your password.',
  },
]
const unchanged = { file: null, previewUrl: '', remove: false }

function toValues(account) {
  return Object.fromEntries(fields.map(({ name }) => [name, account[name]]))
}

// A chosen or removed image stays a draft until the form is saved.
function useImageDraft(kind, account) {
  const [draft, setDraft] = useState(unchanged)
  const [error, setError] = useState('')
  const [failedUrl, setFailedUrl] = useState('')
  const input = useRef(null)
  const hasSaved = account[`has_${kind}`]

  useEffect(() => () => {
    if (draft.previewUrl) URL.revokeObjectURL(draft.previewUrl)
  }, [draft.previewUrl])

  const url = draft.previewUrl
    || (hasSaved && !draft.remove ? accountImageUrl(kind, account.version) : '')

  function clear(remove = false) {
    setDraft({ ...unchanged, remove })
    setError('')
  }

  function choose(event) {
    const [file] = event.target.files
    event.target.value = ''
    if (!file) return
    const problem = photoFileError(file)
    setError(problem)
    if (!problem) setDraft({ file, previewUrl: URL.createObjectURL(file), remove: false })
  }

  return {
    url,
    file: draft.file,
    remove: draft.remove,
    changed: Boolean(draft.file) || draft.remove,
    error: error || (url && failedUrl === url
      ? 'This image could not be displayed. Reload the page or choose another one.'
      : ''),
    clear,
    discard: () => clear(hasSaved),
    open: () => input.current?.click(),
    markFailed: () => setFailedUrl(url),
    inputProps: {
      ref: input,
      type: 'file',
      accept: photoAccept,
      className: 'visually-hidden',
      tabIndex: -1,
      onChange: choose,
    },
  }
}

export function AccountForm({ account: loadedAccount }) {
  const [account, setAccount] = useState(loadedAccount)
  const [values, setValues] = useState(() => toValues(loadedAccount))
  const [saveError, setSaveError] = useState('')
  const [saving, setSaving] = useState(false)
  const photo = useImageDraft('photo', account)
  const cover = useImageDraft('cover', account)
  const errorAlert = useRef(null)

  useEffect(() => {
    if (saveError) errorAlert.current?.focus()
  }, [saveError])

  const initials = initialsOf(account)
  const imagesChanged = photo.changed || cover.changed
  const imageError = photo.error || cover.error

  function undoImages() {
    photo.clear()
    cover.clear()
  }

  async function save(event) {
    event.preventDefault()
    setSaving(true)
    setSaveError('')
    try {
      const saved = await saveSuperAdminAccount(
        { values, version: account.version, images: { photo, cover } },
        document.querySelector('meta[name="csrf-token"]')?.content ?? '',
      )
      setAccount(saved)
      setValues(toValues(saved))
      undoImages()
      toast.add({
        id: 'superadmin-account',
        type: 'success',
        title: 'Account saved.',
        priority: 'low',
        timeout: 5000,
      })
    } catch (error) {
      setSaveError(requestErrorMessage(error))
    } finally {
      setSaving(false)
    }
  }

  return (
    <form className="account-form" onSubmit={save} noValidate aria-busy={saving}>
      <section className="account-hero" aria-labelledby="account-name">
        <div className="account-cover">
          {cover.url && (
            <img src={cover.url} alt="Cover photo preview" onError={cover.markFailed} />
          )}
          <div className="account-cover__actions">
            <Button
              type="button"
              className="account-button account-button--secondary account-button--icon"
              aria-label={cover.url ? 'Edit cover photo' : 'Add cover photo'}
              title={cover.url ? 'Edit cover photo' : 'Add cover photo'}
              disabled={saving}
              onClick={cover.open}
            >
              <SquarePen aria-hidden="true" />
            </Button>
            {cover.url && (
              <Button
                type="button"
                className="account-button account-button--danger account-button--icon"
                aria-label="Remove cover photo"
                title="Remove cover photo"
                disabled={saving}
                onClick={cover.discard}
              >
                <Trash2 aria-hidden="true" />
              </Button>
            )}
          </div>
          <input {...cover.inputProps} aria-label="Cover photo file" />
        </div>

        <div className="account-hero__body">
          <button
            type="button"
            className="account-hero__photo"
            aria-label={photo.url ? 'Change profile photo' : 'Upload profile photo'}
            title={photo.url ? 'Change profile photo' : 'Upload profile photo'}
            disabled={saving}
            onClick={photo.open}
          >
            {/* A new key resets the image loading state, so the fallback returns. */}
            <Avatar key={photo.url || 'fallback'} className="account-hero__avatar">
              {photo.url && (
                <AvatarImage
                  src={photo.url}
                  alt="Profile photo preview"
                  onLoadingStatusChange={(status) => {
                    if (status === 'error') photo.markFailed()
                  }}
                />
              )}
              <AvatarFallback className="account-hero__fallback">
                {initials || <UserRound aria-hidden="true" />}
              </AvatarFallback>
            </Avatar>
            <span className="account-hero__edit">
              <SquarePen aria-hidden="true" />
            </span>
          </button>
          <div className="account-hero__identity">
            <h2 id="account-name">{fullNameOf(account) || account.username}</h2>
            <ul className="account-hero__contacts">
              <li>
                <Mail aria-hidden="true" />
                {account.contact_email || 'No contact email yet'}
              </li>
              <li>
                <Phone aria-hidden="true" />
                {account.contact_number || 'No contact number yet'}
              </li>
            </ul>
          </div>
          <div className="account-hero__actions">
            <span className="account-role">
              <UserRound aria-hidden="true" />
              Super Admin
            </span>
            {photo.url && (
              <Button type="button" className="account-button account-button--danger" disabled={saving} onClick={photo.discard}>
                Remove photo
              </Button>
            )}
          </div>
          <input {...photo.inputProps} aria-label="Profile photo file" />
        </div>

        <div className="account-hero__footer">
          <p className="account-help">JPEG, PNG, or WebP, up to 5 MB each.</p>
          {imageError && <p className="account-error" role="alert">{imageError}</p>}
          {imagesChanged && (
            <div className="account-pending">
              <p role="status">Photo changes are not saved yet.</p>
              <Button type="submit" className="account-button account-button--primary" disabled={saving}>
                Save photos
              </Button>
              <Button type="button" className="account-button account-button--secondary" disabled={saving} onClick={undoImages}>
                Undo
              </Button>
            </div>
          )}
        </div>
      </section>

      <section className="account-card" aria-labelledby="account-details-heading">
        <div className="account-card__heading">
          <h2 id="account-details-heading">Personal information</h2>
        </div>
        <div className="account-fields">
          {fields.map(({ name, id, label, help, size, ...input }) => (
            <Field key={name} className={`account-field account-field--${size}`}>
              <FieldLabel htmlFor={id}>{label}</FieldLabel>
              <Input
                {...input}
                id={id}
                name={name}
                value={values[name]}
                readOnly={saving}
                aria-describedby={help ? `${id}-help` : undefined}
                onChange={(event) => setValues({ ...values, [name]: event.target.value })}
              />
              {help && <FieldDescription id={`${id}-help`}>{help}</FieldDescription>}
            </Field>
          ))}
          <Field className="account-field account-field--full">
            <FieldLabel htmlFor="account-username">Username</FieldLabel>
            <Input id="account-username" value={account.username} readOnly aria-describedby="account-username-help" />
            <FieldDescription id="account-username-help">
              You sign in with this. It cannot be changed here.
            </FieldDescription>
          </Field>
        </div>
        {saveError && (
          <Alert ref={errorAlert} tabIndex={-1} variant="destructive" className="account-alert">
            <AlertTitle>Changes not saved</AlertTitle>
            <AlertDescription>{saveError}</AlertDescription>
          </Alert>
        )}
        <div>
          <Button type="submit" className="account-button account-button--primary" disabled={saving}>
            {saving ? 'Saving changes' : 'Save changes'}
          </Button>
        </div>
      </section>
    </form>
  )
}

export default function SuperAdminAccount() {
  const [revision, setRevision] = useState(0)
  const [result, setResult] = useState({ state: 'loading', account: null })

  useEffect(() => {
    const controller = new AbortController()
    getSuperAdminAccount(undefined, { signal: controller.signal })
      .then((account) => setResult({ state: 'ready', account }))
      .catch(() => {
        if (!controller.signal.aborted) setResult({ state: 'unavailable', account: null })
      })
    return () => controller.abort()
  }, [revision])

  return (
    <div className="superadmin-page account-page">
      <header className="page-header">
        <h1>Account</h1>
        <p>Your profile, password, and account status.</p>
      </header>
      {result.state === 'loading' && <p role="status">Loading your account.</p>}
      {result.state === 'unavailable' && (
        <Alert variant="destructive" className="account-alert">
          <AlertTitle>Your account could not be loaded</AlertTitle>
          <AlertDescription>
            <Button
              type="button"
              className="account-button account-button--secondary"
              onClick={() => {
                setResult({ state: 'loading', account: null })
                setRevision((value) => value + 1)
              }}
            >
              Try again
            </Button>
          </AlertDescription>
        </Alert>
      )}
      {result.state === 'ready' && (
        <div className="account-sections">
          <AccountForm account={result.account} />
          <PasswordCard />
          <DeactivateCard />
        </div>
      )}
    </div>
  )
}
