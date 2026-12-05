import { useEffect, useRef, useState } from 'react'
import {
  ArrowLeft, ArrowRight, Cake, CalendarCheck, CalendarDays, Check, GraduationCap, Mail, Search, Send,
  TriangleAlert, User, FileUp,
} from 'lucide-react'
import { Button, buttonVariants } from '../../components/ui/button.jsx'
import { Input } from '../../components/ui/input.jsx'
import {
  assessAge,
  completedMonths,
  eligibilityMessage,
  formatAge,
  formatAgeRange,
  formatDate,
} from '../../features/shared/enrollment.js'
import { codeError, emailError, messages } from '../../features/shared/enrollmentValidation.js'
import { clearDraft, keepDraft, readDraft, writeDraft } from '../../features/shared/enrollmentDraft.js'
import { enrollmentSteps } from '../../features/shared/enrollmentSteps.js'
import { useDraft } from '../../hooks/use-draft.js'
import { requestJson } from '../../lib/api.js'
import EnrollmentApplication from './EnrollmentApplication.jsx'
import { SchoolArt, StepList, StepProgress } from './EnrollmentSteps.jsx'
import './PublicNotice.css'
import './Enrollment.css'

const portalPath = '/api/public/enrollment'

const assistedPath = '/api/teacher/enrollment/applications'

function postJson(path, body, url = `${portalPath}${path}`) {
  return requestJson(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-CSRF-Token': document.querySelector('meta[name="csrf-token"]')?.content ?? '',
    },
    body: JSON.stringify(body),
  })
}

function failureText(error) {
  if (error.status === 429) return 'Too many tries. Wait a while, then try again.'
  if (error.status === 400 || error.status === 503) return error.message
  return 'Something went wrong. Refresh the page and try again.'
}

export function EmailVerification({ onClosed, onVerified, followUp = false, initialStep = 'email' }) {
  // Follow-up keeps its own draft, apart from an application being filled in.
  const prefix = followUp ? 'follow-up-' : ''
  const [step, setStep] = useState(() => (readDraft(`${prefix}code-sent`, false) ? 'code' : initialStep))
  const [email, setEmail] = useDraft(`${prefix}email`, '')
  const [code, setCode] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function submit(event, path, body, nextStep) {
    event.preventDefault()
    const [value, check, inputId] = path === '/email-code'
      ? [body.email, emailError, 'guardian-email']
      : [body.code, codeError, 'guardian-code']
    const invalid = check(value)
    setError(invalid)
    if (invalid) {
      document.getElementById(inputId)?.focus()
      return
    }
    setBusy(true)
    try {
      await postJson(followUp && path === '/email-code' ? `${path}?follow_up=1` : path, body)
      writeDraft(`${prefix}code-sent`, nextStep === 'code')
      setStep(nextStep)
      setCode('')
      if (nextStep === 'verified') {
        if (followUp) writeDraft(`${prefix}code-sent`, false)
        onVerified?.()
      }
    } catch (failure) {
      if (failure.status === 403) onClosed()
      else setError(failureText(failure))
    } finally {
      setBusy(false)
    }
  }

  const errorProps = error
    ? { 'aria-invalid': true, 'aria-describedby': 'enrollment-email-error' }
    : {}

  return (
    <section className="enrollment__email" aria-labelledby="enrollment-email-heading">
      <h2 id="enrollment-email-heading">Verify your email</h2>
      {step === 'email' && <p>We’ll send a 6-digit code to confirm this email address.</p>}
      {step === 'email' && (
        <form
          className="enrollment__form"
          noValidate
          onSubmit={(event) => submit(event, '/email-code', { email: email.trim() }, 'code')}
        >
          <label htmlFor="guardian-email">Guardian’s email</label>
          <span className="enrollment__input">
            <Mail />
            <Input
              id="guardian-email"
              type="email"
              autoComplete="email"
              placeholder="Enter guardian’s email address"
              required
              value={email}
              onChange={(event) => {
                setEmail(event.target.value)
                setError('')
              }}
              {...errorProps}
            />
          </span>
          <Button type="submit" variant="ghost" className="enrollment__submit" disabled={busy}>
            <Send />
            Send code
          </Button>
        </form>
      )}
      {step === 'code' && (
        <form
          className="enrollment__form"
          noValidate
          onSubmit={(event) => submit(event, '/email-code/verify', { code: code.trim() }, 'verified')}
        >
          <p role="status">A code was sent to {email}. It expires in 10 minutes.</p>
          <label htmlFor="guardian-code">6-digit code</label>
          <Input
            id="guardian-code"
            inputMode="numeric"
            autoComplete="one-time-code"
            required
            value={code}
            onChange={(event) => {
              setCode(event.target.value)
              setError('')
            }}
            {...errorProps}
          />
          <Button type="submit" variant="ghost" className="enrollment__submit" disabled={busy}>
            Verify code
          </Button>
          {/* Plain button: Bootstrap's !important utilities override the shadcn link variant. */}
          <button
            type="button"
            className="enrollment__change"
            onClick={() => {
              writeDraft(`${prefix}code-sent`, false)
              setStep('email')
              setError('')
            }}
          >
            Change email or send a new code
          </button>
        </form>
      )}
      {step === 'verified' && (
        <p role="status">Email verified.</p>
      )}
      {error && (
        <p id="enrollment-email-error" className="enrollment__error" role="alert">{error}</p>
      )}
    </section>
  )
}

export function EligibilityResult({ assessment, contact }) {
  const message = eligibilityMessage(assessment, contact)
  const eligible = assessment.result === 'eligible'
  const Icon = eligible ? Check : TriangleAlert
  return (
    <div className={`enrollment__result enrollment__result--icon enrollment__result--${eligible ? 'ok' : 'blocked'}`}>
      <span className="enrollment__result-icon"><Icon /></span>
      <div>
        <h2>{message.title}</h2>
        <p>{message.detail}</p>
        {message.review && <p>{message.review}</p>}
      </div>
    </div>
  )
}

export function ProgramList({ programs, matched }) {
  return (
    <ul className="enrollment-programs" aria-label="Age programs">
      {programs.map((program) => (
        <li key={program.name} className={program.name === matched ? 'is-match' : undefined}>
          <span className="enrollment-programs__icon"><GraduationCap /></span>
          <div>
            <span className="enrollment-programs__name">{program.name}</span>
            <strong>{formatAgeRange(program.min_age_months, program.max_age_months)}</strong>
            <span>{program.min_age_months} to {program.max_age_months} months</span>
          </div>
          {/* A mark, not a radio button: the birth date decides the program. */}
          {program.name === matched && (
            <span className="enrollment-programs__mark">
              <Check />
              <span className="sr-only">Fits your child’s age</span>
            </span>
          )}
        </li>
      ))}
    </ul>
  )
}

export function AgeIndicator({ birthDate, cutoff, today }) {
  const atCutoff = completedMonths(birthDate, cutoff)
  return (
    <dl className="enrollment-age">
      <div>
        <Cake />
        <dt>Age on {formatDate(cutoff)}</dt>
        <dd>{atCutoff < 0 ? 'Not born yet' : formatAge(atCutoff)}</dd>
      </div>
      <div>
        <User />
        <dt>Age today</dt>
        <dd>{formatAge(completedMonths(birthDate, today))}</dd>
      </div>
      <div>
        <CalendarCheck />
        <dt>Date of birth</dt>
        <dd>{formatDate(birthDate)}</dd>
      </div>
    </dl>
  )
}

function EnrollmentFlow({ portal, assisted, step, onStep, onClosed, onRestart, onNoticeChanged }) {
  const [birthDate, setBirthDate] = useDraft('birth-date', '')
  const [savedOutcome, setOutcome] = useDraft('outcome', { state: 'idle' })
  const [verified, setVerified] = useDraft('verified', false)
  const [started, setStarted] = useDraft('started', false)
  const [checking, setChecking] = useState(false)
  // Why the server refused this birth date on Send.
  const [refused, setRefused] = useState('')
  // A reload ends any request in flight, so "checking" is never restored.
  const outcome = checking ? { state: 'checking' } : savedOutcome
  const today = new Date().toLocaleDateString('en-CA')
  // A half-typed year such as 0002 is not a date of birth yet.
  const complete = /^\d{4}-\d{2}-\d{2}$/.test(birthDate) && birthDate >= '1900' && birthDate <= today

  // Empty when the date can still be sent.
  function birthProblem() {
    if (!complete) return messages.birthDate
    return assessAge(birthDate, portal).result === 'eligible'
      ? ''
      : 'Your child is outside the age range for this school year.'
  }

  async function check(event) {
    event.preventDefault()
    setRefused('')
    if (!/^\d{4}-\d{2}-\d{2}$/.test(birthDate) || birthDate > today) {
      setOutcome({ state: 'invalid' })
      return
    }
    // An out-of-range date is stopped here; an in-range one is confirmed by the server.
    const local = assessAge(birthDate, portal)
    if (local.result !== 'eligible') {
      setOutcome({ state: 'assessed', assessment: local })
      return
    }
    setChecking(true)
    try {
      const response = await postJson('/eligibility', { birth_date: birthDate })
      setOutcome({ state: 'assessed', assessment: response.data })
    } catch (error) {
      if (error.status === 403) onClosed()
      else setOutcome({ state: 'failed' })
    } finally {
      setChecking(false)
    }
  }

  const birthError = refused || (outcome.state === 'invalid' ? messages.birthDate : '')
  const eligible = outcome.state === 'assessed' && outcome.assessment.result === 'eligible'
  const minAge = Math.min(...portal.programs.map((program) => program.min_age_months))
  const maxAge = Math.max(...portal.programs.map((program) => program.max_age_months))

  function apply() {
    setStarted(true)
    onStep(1)
  }

  return (
    <>
      {step === 0 && (
    <div className="enrollment-panel enrollment-eligibility">
      <p className="enrollment__term">
        School year {portal.school_year}. Age is counted based on {formatDate(portal.age_cutoff_on)}.
      </p>
      <ProgramList
        programs={portal.programs}
        matched={complete ? assessAge(birthDate, portal).program : null}
      />
      <form className="enrollment__form enrollment__form--age" onSubmit={check} noValidate>
        <label htmlFor="child-birth-date">Child’s date of birth</label>
        <div className="enrollment__check">
          <span className="enrollment__input">
            <CalendarDays />
            <Input
              id="child-birth-date"
              type="date"
              max={today}
              required
              value={birthDate}
              aria-invalid={Boolean(birthError)}
              aria-describedby={birthError ? 'child-birth-date-error' : undefined}
              onChange={(event) => {
                setBirthDate(event.target.value)
                setOutcome({ state: 'idle' })
                setRefused('')
              }}
            />
          </span>
          <Button type="submit" variant="ghost" className="enrollment__submit" disabled={outcome.state === 'checking'}>
            <Search />
            Check age eligibility
          </Button>
        </div>
        {birthError && (
          <p id="child-birth-date-error" className="enrollment__error" role="alert">{birthError}</p>
        )}
      </form>
      <div aria-live="polite">
        {complete && <AgeIndicator birthDate={birthDate} cutoff={portal.age_cutoff_on} today={today} />}
      </div>
      <div aria-live="polite">
        {outcome.state === 'checking' && <p>Checking eligibility…</p>}
        {outcome.state === 'failed' && (
          <p className="enrollment__error">Eligibility could not be checked right now. Try again.</p>
        )}
        {outcome.state === 'assessed' && (
          <EligibilityResult assessment={outcome.assessment} contact={portal.eligibility_contact} />
        )}
      </div>
      {eligible && !assisted && !verified && (
        <EmailVerification
          onClosed={onClosed}
          onVerified={() => {
            setVerified(true)
            apply()
          }}
        />
      )}
      {eligible && (assisted || verified) && (
        <div className="enrollment__footer">
          {!assisted && <p role="status">Email verified.</p>}
          <Button type="button" variant="ghost" className="enrollment__submit" onClick={apply}>
            Continue
            <ArrowRight aria-hidden="true" />
          </Button>
        </div>
      )}
    </div>
      )}
      {started && (
        <EnrollmentApplication
          step={step}
          onStep={onStep}
          birthDate={birthDate}
          ageRule={`Children must be ${formatAge(minAge)} to ${formatAge(maxAge)} old as of ${formatDate(portal.age_cutoff_on)}.`}
          privacyVersion={portal.privacy_version}
          birthProblem={birthProblem}
          onBirthRefused={(message) => {
            setRefused(message)
            setOutcome({ state: 'idle' })
          }}
          onNoticeChanged={onNoticeChanged}
          postJson={assisted ? (path, body) => postJson(path, body, assistedPath) : postJson}
          assisted={assisted}
          documents={portal.documents ?? []}
          onClosed={onClosed}
          onAnother={onRestart}
          Verification={EmailVerification}
        />
      )}
    </>
  )
}

export default function Enrollment({ initialResult, assisted = false }) {
  const [result, setResult] = useState(initialResult ?? { state: 'loading' })
  const [step, setStep] = useDraft('step', 0)
  const [round, setRound] = useState(0)
  const heading = useRef(null)
  const shown = useRef(0)
  const open = result.state === 'open'

  useEffect(() => {
    const controller = new AbortController()
    requestJson(portalPath, { signal: controller.signal })
      .then(({ data }) => {
        if (!data.open) clearDraft()
        // The mode is part of the stamp: one mode never shows the other's answers.
        else if (!keepDraft(assisted ? `${data.school_year} assisted` : data.school_year)) setStep(0)
        setResult(data.open ? { state: 'open', portal: data } : { state: 'closed' })
      })
      .catch(() => {
        if (!controller.signal.aborted) setResult({ state: 'unavailable' })
      })
    return () => controller.abort()
  }, [assisted, setStep])

  // A new Privacy Notice was published: take its version, keep the answers.
  async function refreshNotice() {
    try {
      const { data } = await requestJson(portalPath)
      if (data.open) setResult({ state: 'open', portal: data })
    } catch {
      // The next Send is refused again and retries this.
    }
  }

  // Move focus to the new step's heading, not on first render.
  useEffect(() => {
    if (shown.current !== step) heading.current?.focus()
    shown.current = step
  }, [step])

  const header = (
    <header className="enrollment__header">
      <span className="enrollment__header-icon"><CalendarDays aria-hidden="true" /></span>
      <div>
        <h1 id="enrollment-heading">
          {result.state === 'closed' ? 'Enrollment Closed' : 'Daycare Enrollment'}
        </h1>
        {open && (
          <p>
            {assisted
              ? <strong>Assisted walk-in: you are helping a guardian apply.</strong>
              : 'Apply for enrollment at iCare Daycare Center.'}
          </p>
        )}
      </div>
    </header>
  )
  // A link styled as the shadcn button: it goes to another page.
  const followUpLink = (
    <a
      className={buttonVariants({ variant: 'ghost', className: 'enrollment__back enrollment__follow-up' })}
      href={assisted ? '/enroll/assisted/follow-up' : '/enroll/follow-up'}
    >
      <FileUp aria-hidden="true" />
      Already applied? Send missing documents
    </a>
  )
  const privacy = (
    <div className="public-notice__actions">
      <a className="public-notice__link" href="/privacy-notice">Privacy Notice</a>
    </div>
  )
  const current = enrollmentSteps[Math.min(step, enrollmentSteps.length - 1)]

  return (
    <main className={`public-notice public-notice--enroll${open ? ' public-notice--wizard' : ''}`}>
      <div className="enrollment__topbar">
        <img src="/static/icare_logo2.png" alt="ICARE" className="public-notice__logo" />
        <a className="enrollment__back" href={assisted ? '/teacher/enrollment' : '/login'}>
          <ArrowLeft aria-hidden="true" />
          {assisted ? 'Back to Teacher Portal' : 'Back to Login'}
        </a>
      </div>
      <article className="public-notice__card enrollment" aria-labelledby="enrollment-heading">
        {!open && (
          <>
            {header}
            {result.state === 'loading' && <p role="status" aria-busy="true">Loading enrollment…</p>}
            {result.state === 'closed' && <p>Online enrollment is not open at this time.</p>}
            {result.state === 'closed' && <p>{followUpLink}</p>}
            {result.state === 'unavailable' && (
              <p role="alert">Enrollment could not be loaded. Refresh the page to try again.</p>
            )}
            {privacy}
          </>
        )}
        {open && (
          <>
            <div className="enrollment__rail">
              {header}
              <StepList current={step} />
              <SchoolArt />
            </div>
            <div className="enrollment__main">
              <StepProgress current={step}>{privacy}</StepProgress>
              <div className="enrollment__step-heading">
                <h2 ref={heading} tabIndex={-1}>{current.title}</h2>
                <p>{assisted && step === 0 ? 'Check the child’s age to start.' : current.intro}</p>
              </div>
              <EnrollmentFlow
                key={round}
                portal={result.portal}
                assisted={assisted}
                step={step}
                onStep={setStep}
                onNoticeChanged={refreshNotice}
                onClosed={() => {
                  clearDraft()
                  setResult({ state: 'closed' })
                }}
                onRestart={() => {
                  clearDraft()
                  setStep(0)
                  setRound((value) => value + 1)
                }}
              />
              {step === 0 && followUpLink}
            </div>
          </>
        )}
      </article>
    </main>
  )
}
