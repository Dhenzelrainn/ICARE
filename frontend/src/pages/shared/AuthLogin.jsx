import { useEffect, useState } from 'react'
import { ArrowRight, CircleCheck, Eye, EyeOff, FileText, ShieldCheck } from 'lucide-react'
import { toast } from 'sonner'
import { Button } from '../../components/ui/button.jsx'
import { Field, FieldGroup, FieldLabel } from '../../components/ui/field.jsx'
import { Input } from '../../components/ui/input.jsx'
import {
  InputGroup,
  InputGroupAddon,
  InputGroupButton,
  InputGroupInput,
} from '../../components/ui/input-group.jsx'
import { Toaster } from '../../components/ui/sonner.jsx'

const errorCategories = ['error', 'danger']
const toastDescriptions = { 'Signed out successfully': 'See you again soon!' }

const noMessages = []

export function AuthLogin({ csrfToken, messages = noMessages }) {
  const [passwordVisible, setPasswordVisible] = useState(false)
  const visibleMessages = Array.isArray(messages)
    ? messages.filter(
      (entry) =>
        Array.isArray(entry) &&
        typeof entry[0] === 'string' &&
        typeof entry[1] === 'string',
    )
    : []
  // Errors stay beside the form; every other notice is a toast.
  const errors = visibleMessages.filter(([category]) => errorCategories.includes(category))

  useEffect(() => {
    if (!Array.isArray(messages)) return
    for (const entry of messages) {
      const [category, message] = Array.isArray(entry) ? entry : []
      if (typeof message !== 'string' || errorCategories.includes(category)) continue
      const success = category === 'success'
      const show = success ? toast.success : toast.info
      show(message, {
        id: message,
        duration: 6000,
        className: 'login-toast',
        description: toastDescriptions[message],
        ...(success && {
          icon: (
            <span className="login-toast__check">
              <CircleCheck aria-hidden="true" />
            </span>
          ),
        }),
      })
    }
  }, [messages])

  return (
    <>
      {/* Outside <main>: the login grid would give the toaster its own cell. */}
      <Toaster theme="light" position="top-right" closeButton />
      <main className="login-layout">
        <section
          className="brand-panel"
          aria-label="iCARE Daycare Management System"
        >
          <p className="brand-eyebrow">Daycare Management System</p>
          <img
            className="brand-logo"
            src="/static/icare-logo3.png"
            alt="iCARE Daycare Management System"
            width="2172"
            height="724"
            fetchPriority="high"
          />
          <p className="brand-heading">
            Every little one, cared for<br className="brand-heading__break" />
            and accounted for.
          </p>
          <p className="brand-copy">
            Manage attendance, enrollment, and parent updates in one place.
          </p>
        </section>

        <section className="login-panel" aria-labelledby="login-title">
          <div className="login-card">
            <header className="login-card__header">
              <h1 id="login-title">Welcome back!</h1>
              <p>Log in to your iCARE account.</p>
            </header>

            {errors.length > 0 && (
              <div className="login-messages">
                {errors.map(([category, message], index) => (
                  <p
                    key={`${category}-${index}`}
                    className="login-message login-message--error"
                    role="alert"
                    aria-live="assertive"
                  >
                    {message}
                  </p>
                ))}
              </div>
            )}

            <form action="/login" method="post" className="login-form">
              <input
                type="hidden"
                name="csrf_token"
                value={csrfToken}
              />

              <FieldGroup>
                <Field>
                  <FieldLabel htmlFor="username">Username</FieldLabel>
                  <Input
                    type="text"
                    id="username"
                    name="username"
                    autoComplete="username"
                    placeholder="Enter your username"
                    required
                  />
                </Field>

                <Field>
                  <FieldLabel htmlFor="password">Password</FieldLabel>
                  <InputGroup>
                    <InputGroupInput
                      type={passwordVisible ? 'text' : 'password'}
                      id="password"
                      name="password"
                      autoComplete="current-password"
                      placeholder="Enter your password"
                      required
                    />
                    <InputGroupAddon align="inline-end">
                      <InputGroupButton
                        className="password-toggle"
                        size="icon-sm"
                        aria-label={passwordVisible ? 'Hide password' : 'Show password'}
                        aria-controls="password"
                        aria-pressed={passwordVisible}
                        onClick={() => setPasswordVisible((visible) => !visible)}
                      >
                        {passwordVisible
                          ? <Eye aria-hidden="true" />
                          : <EyeOff aria-hidden="true" />}
                      </InputGroupButton>
                    </InputGroupAddon>
                  </InputGroup>
                </Field>

                <Button type="submit" variant="ghost" className="login-submit">
                  Log in
                </Button>

                <div className="login-enroll">
                  <p>New to our daycare?</p>
                  <a href="/enroll">
                    <FileText aria-hidden="true" />
                    Apply for enrollment
                    <ArrowRight aria-hidden="true" />
                  </a>
                </div>

                <div className="login-stripe" aria-hidden="true">
                  <span />
                  <span />
                  <span />
                  <span />
                  <span />
                </div>
              </FieldGroup>
            </form>
            <a className="login-privacy" href="/privacy-notice">
              <ShieldCheck aria-hidden="true" />
              <span>Privacy Notice</span>
            </a>
          </div>
        </section>
      </main>
    </>
  )
}
