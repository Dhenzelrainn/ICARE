import { useState } from 'react'

const messageKinds = {
  error: 'error',
  danger: 'error',
  success: 'success',
}

function LoginMessage({ category, message }) {
  const kind = Object.hasOwn(messageKinds, category)
    ? messageKinds[category]
    : 'info'
  const isError = kind === 'error'

  return (
    <p
      className={`login-message login-message--${kind}`}
      role={isError ? 'alert' : 'status'}
      aria-live={isError ? 'assertive' : 'polite'}
    >
      {message}
    </p>
  )
}

export function AuthLogin({ csrfToken, messages = [] }) {
  const [passwordVisible, setPasswordVisible] = useState(false)
  const visibleMessages = Array.isArray(messages)
    ? messages.filter(
      (entry) =>
        Array.isArray(entry) &&
        typeof entry[0] === 'string' &&
        typeof entry[1] === 'string',
    )
    : []

  return (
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

          {visibleMessages.length > 0 && (
            <div className="login-messages">
              {visibleMessages.map(([category, message], index) => (
                <LoginMessage
                  key={`${category}-${index}`}
                  category={category}
                  message={message}
                />
              ))}
            </div>
          )}

          <form action="/login" method="post" className="login-form">
            <input
              type="hidden"
              name="csrf_token"
              value={csrfToken}
            />

            <div className="login-field">
              <label htmlFor="username">Username</label>
              <div className="login-input">
                <svg
                  aria-hidden="true"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.8"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                >
                  <circle cx="12" cy="8" r="4" />
                  <path d="M5 21a7 7 0 0 1 14 0" />
                </svg>
                <input
                  type="text"
                  id="username"
                  name="username"
                  autoComplete="username"
                  placeholder="Enter your username"
                  required
                />
              </div>
            </div>

            <div className="login-field">
              <label htmlFor="password">Password</label>
              <div className="login-input">
                <svg
                  aria-hidden="true"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.8"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                >
                  <rect x="4" y="11" width="16" height="10" rx="2.5" />
                  <path d="M8 11V8a4 4 0 0 1 8 0v3" />
                  <circle cx="12" cy="16" r="1.2" />
                </svg>
                <input
                  type={passwordVisible ? 'text' : 'password'}
                  id="password"
                  name="password"
                  autoComplete="current-password"
                  placeholder="Enter your password"
                  required
                />
                <button
                  className="password-toggle"
                  id="password-toggle"
                  type="button"
                  aria-label={passwordVisible ? 'Hide password' : 'Show password'}
                  aria-controls="password"
                  aria-pressed={passwordVisible}
                  onClick={() => setPasswordVisible((visible) => !visible)}
                >
                  <svg
                    data-password-toggle-icon="true"
                    aria-hidden="true"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="1.8"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  >
                    <path d="M2.062 12.348a1 1 0 0 1 0-.696 10.75 10.75 0 0 1 19.876 0 1 1 0 0 1 0 .696 10.75 10.75 0 0 1-19.876 0" />
                    <circle cx="12" cy="12" r="3" />
                    <path
                      className="password-eye-slash"
                      d="m3 3 18 18"
                    />
                  </svg>
                </button>
              </div>
            </div>

            <button type="submit" className="login-submit">
              Log in
            </button>

            <div className="login-stripe" aria-hidden="true">
              <span />
              <span />
              <span />
              <span />
              <span />
            </div>
          </form>
          <a className="login-privacy" href="/privacy-notice">Privacy Notice</a>
        </div>
      </section>
    </main>
  )
}
