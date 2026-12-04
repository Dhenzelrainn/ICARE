import { useState } from 'react'
import { Alert, AlertDescription, AlertTitle } from '../../../components/ui/alert.jsx'
import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogTitle,
  AlertDialogTrigger,
} from '../../../components/ui/alert-dialog.jsx'
import { Button } from '../../../components/ui/button.jsx'
import { Field, FieldDescription, FieldLabel } from '../../../components/ui/field.jsx'
import { Input } from '../../../components/ui/input.jsx'
import {
  deactivateAccount,
  passwordProblem,
  requestErrorMessage,
  updatePassword,
} from '../../../features/superadmin/account/superAdminAccount.js'

const emptyPasswords = { current_password: '', new_password: '', confirm_password: '' }
const passwordFields = [
  { name: 'current_password', id: 'account-current-password', label: 'Current password', autoComplete: 'current-password' },
  { name: 'new_password', id: 'account-new-password', label: 'New password', autoComplete: 'new-password', help: '8 to 72 characters.' },
  { name: 'confirm_password', id: 'account-confirm-password', label: 'Confirm new password', autoComplete: 'new-password' },
]

function csrfToken() {
  return document.querySelector('meta[name="csrf-token"]')?.content ?? ''
}

// Both actions end the session, so the next screen is the sign-in page.
function leaveToSignIn() {
  window.location.assign('/login')
}

export function PasswordCard() {
  const [values, setValues] = useState(emptyPasswords)
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  async function save(event) {
    event.preventDefault()
    const problem = passwordProblem(values)
    setError(problem)
    if (problem) return
    setSaving(true)
    try {
      await updatePassword(values, csrfToken())
      leaveToSignIn()
    } catch (failure) {
      setError(requestErrorMessage(failure))
      setSaving(false)
    }
  }

  return (
    <form className="account-card" onSubmit={save} noValidate aria-busy={saving} aria-labelledby="account-password-heading">
      <div className="account-card__heading">
        <h2 id="account-password-heading">Update password</h2>
        <p>Use a long password you do not use anywhere else. You will sign in again after saving.</p>
      </div>
      <div className="account-stack">
        {passwordFields.map(({ name, id, label, help, autoComplete }) => (
          <Field key={name} className="account-field">
            <FieldLabel htmlFor={id}>{label}</FieldLabel>
            <Input
              id={id}
              name={name}
              type="password"
              autoComplete={autoComplete}
              maxLength={1024}
              value={values[name]}
              readOnly={saving}
              aria-describedby={help ? `${id}-help` : undefined}
              onChange={(event) => setValues({ ...values, [name]: event.target.value })}
            />
            {help && <FieldDescription id={`${id}-help`}>{help}</FieldDescription>}
          </Field>
        ))}
      </div>
      {error && (
        <Alert variant="destructive">
          <AlertTitle>Password not changed</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}
      <div>
        <Button type="submit" className="account-button account-button--primary" disabled={saving}>
          {saving ? 'Updating password' : 'Update password'}
        </Button>
      </div>
    </form>
  )
}

export function DeactivateCard() {
  const [open, setOpen] = useState(false)
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [working, setWorking] = useState(false)

  function changeOpen(next) {
    if (working) return
    setOpen(next)
    setPassword('')
    setError('')
  }

  async function deactivate(event) {
    event.preventDefault()
    if (!password) {
      setError('Enter your password to continue.')
      return
    }
    setWorking(true)
    setError('')
    try {
      await deactivateAccount(password, csrfToken())
      leaveToSignIn()
    } catch (failure) {
      setError(requestErrorMessage(failure))
      setWorking(false)
    }
  }

  return (
    <section className="account-card account-card--danger" aria-labelledby="account-deactivate-heading">
      <div className="account-card__heading">
        <h2 id="account-deactivate-heading">Deactivate account</h2>
        <p>
          You will be signed out and cannot sign in until the account is
          reactivated in the system database. Your records are kept.
        </p>
      </div>
      <div>
        <AlertDialog open={open} onOpenChange={changeOpen}>
          <AlertDialogTrigger
            render={<Button type="button" className="account-button account-button--danger-fill" />}
          >
            Deactivate account
          </AlertDialogTrigger>
          <AlertDialogContent className="account-dialog">
            <form className="account-stack" onSubmit={deactivate} noValidate>
              <AlertDialogTitle>Deactivate your account?</AlertDialogTitle>
              <AlertDialogDescription>
                Enter your password to confirm. You will be signed out right away.
              </AlertDialogDescription>
              <Field className="account-field">
                <FieldLabel htmlFor="account-deactivate-password">Password</FieldLabel>
                <Input
                  id="account-deactivate-password"
                  type="password"
                  autoComplete="current-password"
                  maxLength={1024}
                  value={password}
                  readOnly={working}
                  onChange={(event) => setPassword(event.target.value)}
                />
              </Field>
              {error && <p className="account-error" role="alert">{error}</p>}
              <div className="account-dialog__actions">
                <AlertDialogCancel className="account-button account-button--secondary" disabled={working}>
                  Cancel
                </AlertDialogCancel>
                <Button type="submit" className="account-button account-button--danger-fill" disabled={working}>
                  {working ? 'Deactivating' : 'Deactivate'}
                </Button>
              </div>
            </form>
          </AlertDialogContent>
        </AlertDialog>
      </div>
    </section>
  )
}
