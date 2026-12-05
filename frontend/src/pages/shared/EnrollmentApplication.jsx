import { useEffect, useState } from 'react'
import { ArrowLeft, ArrowRight, Info, Send } from 'lucide-react'
import { Button } from '../../components/ui/button.jsx'
import { Checkbox } from '../../components/ui/checkbox.jsx'
import { Field, FieldDescription, FieldError, FieldLabel } from '../../components/ui/field.jsx'
import { Input } from '../../components/ui/input.jsx'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../../components/ui/select.jsx'
import { Textarea } from '../../components/ui/textarea.jsx'
import { formatDate } from '../../features/shared/enrollment.js'
import {
  applicationSections,
  emptyApplication,
  toSubmission,
} from '../../features/shared/enrollmentApplication.js'
import { cleanValue, emailError, messages, stepOf, validateFields } from '../../features/shared/enrollmentValidation.js'
import { documentUrl, sendFile } from '../../features/shared/enrollmentDocuments.js'
import { useBarangays } from '../../hooks/use-barangays.js'
import { useDraft } from '../../hooks/use-draft.js'
import DocumentStep from './DocumentStep.jsx'
import DocumentUploads from './DocumentUploads.jsx'
import BarangayField from './PlaceField.jsx'
import ReviewSummary from './ReviewSummary.jsx'

// Which approved field sections each wizard step shows.
const stepSections = {
  1: ['Child', 'Health and preference'],
  2: ['Guardian', 'Emergency contact'],
}

const fieldNames = applicationSections.flatMap((section) => section.fields.map((field) => field.name))
const formOrder = ['birth_date', ...fieldNames, 'privacy_consent']
const without = (errors, name) => Object.fromEntries(Object.entries(errors).filter(([key]) => key !== name))
const controlId = (name) => (name === 'birth_date' ? 'child-birth-date' : `application-${name}`)

// A null value is the blank choice, which only optional dropdowns offer.
function ChoiceField({ options, required, value, onChange, ...trigger }) {
  const items = [
    ...(required ? [] : [{ value: null, label: 'No preference' }]),
    ...options.map((option) => ({ value: option, label: option })),
  ]
  return (
    <Select items={items} value={value || null} onValueChange={(next) => onChange(next ?? '')}>
      <SelectTrigger {...trigger} aria-required={required || undefined}>
        <SelectValue placeholder={required ? 'Choose one' : 'No preference'} />
      </SelectTrigger>
      <SelectContent className="enrollment-select__popup" alignItemWithTrigger={false}>
        {items.map((item) => (
          <SelectItem key={item.label} value={item.value} className="enrollment-select__item">{item.label}</SelectItem>
        ))}
      </SelectContent>
    </Select>
  )
}

function ApplicationField({ field, value, error, barangays, onChange }) {
  const { name, label, options, long, wide, hint, required, place, ...rest } = field
  const id = controlId(name)
  const described = [error && `${id}-error`, hint && `${id}-hint`].filter(Boolean).join(' ')
  const aria = { 'aria-invalid': error ? true : undefined, 'aria-describedby': described || undefined }
  const props = {
    id,
    name,
    value,
    required,
    ...aria,
    onChange: (event) => onChange(name, event.target.value),
    // A valid initial shows as it will be saved; anything else stays as typed.
    onBlur: name.endsWith('middle_name') ? () => onChange(name, cleanValue(name, value), true) : undefined,
  }
  return (
    <Field className={`enrollment-application__field${long || wide ? ' enrollment-application__field--wide' : ''}`}>
      <FieldLabel htmlFor={id}>
        {required ? label : `${label} (optional)`}
        {required && <span className="enrollment-application__required" aria-hidden="true"> *</span>}
      </FieldLabel>
      {place && (
        <BarangayField
          id={id}
          list={barangays}
          value={value}
          onChange={(next) => onChange(name, next)}
          {...aria}
        />
      )}
      {options && (
        <ChoiceField
          id={id}
          options={options}
          required={required}
          value={value}
          onChange={(next) => onChange(name, next)}
          {...aria}
        />
      )}
      {long && <Textarea rows={3} {...props} {...rest} />}
      {!place && !options && !long && <Input {...props} {...rest} />}
      {/* Not an alert each: the form announces one summary and focuses the first field. */}
      {error && (
        <FieldError id={`${id}-error`} className="enrollment__error" role={undefined} tabIndex={-1}>{error}</FieldError>
      )}
      {hint && <FieldDescription id={`${id}-hint`}>{hint}</FieldDescription>}
    </Field>
  )
}

export function ApplicationResult({ result, onAnother, assisted = false, failed }) {
  return (
    <section className="enrollment__result enrollment__result--ok" role="status">
      <h2>{result.already_received ? 'We already have this application' : 'Application sent'}</h2>
      <p>Reference number: <strong>{result.reference}</strong></p>
      <p>Status: {result.status}. Program: {result.program}.</p>
      {result.documents?.length > 0 ? (
        <>
          <p>Documents. Anything “To follow” can be sent later with your reference number.</p>
          <DocumentUploads initial={result.documents} assisted={assisted} failed={failed} />
        </>
      ) : result.missing_documents.length > 0 && (
        <p>Still needed: {result.missing_documents.join(', ')}.</p>
      )}
      <p>Keep the reference number. Sending the application is not an approval.</p>
      <button type="button" className="enrollment__change" onClick={onAnother}>
        Apply for another child
      </button>
    </section>
  )
}

export function BackButton({ onClick }) {
  return (
    <Button type="button" variant="ghost" className="enrollment__back" onClick={onClick}>
      <ArrowLeft aria-hidden="true" />
      Back
    </Button>
  )
}

// Stays mounted while `step` is 0, so typed answers survive going back to eligibility.
export default function EnrollmentApplication({
  step, onStep, birthDate, ageRule, privacyVersion, postJson, onClosed, onAnother, Verification,
  birthProblem, onBirthRefused, onNoticeChanged, assisted = false, documents = [],
}) {
  const [values, setValues] = useDraft('values', emptyApplication)
  // The notice version the applicant accepted, so a newer notice asks again.
  const [accepted, setAccepted] = useDraft('consent-version', null)
  const consent = accepted === privacyVersion
  const noticeChanged = accepted !== null && !consent
  const barangays = useBarangays()
  const [errors, setErrors] = useState({})
  const [focus, setFocus] = useState(null)
  // Came from the review to correct something, so go straight back to it.
  const [returning, setReturning] = useDraft('returning', false)
  const [reverify, setReverify] = useState(false)
  // Never saved: the Teacher confirms again each time.
  const [attested, setAttested] = useState(false)
  // File objects cannot be saved in a draft.
  const [files, setFiles] = useState({})
  const [failed, setFailed] = useState({})
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useDraft('result', null)

  // After the step has rendered, and after the wizard moved focus to its heading.
  useEffect(() => {
    if (!focus) return undefined
    const timer = setTimeout(() => {
      const id = controlId(focus.name)
      const control = document.getElementById(id)
      const target = control && !control.disabled
        ? control
        : document.getElementById(`${id}-retry`) ?? document.getElementById(`${id}-error`)
      target?.focus()
    }, 0)
    return () => clearTimeout(timer)
  }, [focus])

  function change(name, value, keepError = false) {
    setValues((current) => ({ ...current, [name]: value }))
    if (!keepError) setErrors((current) => without(current, name))
  }

  // Shows the errors on the earliest affected step and focuses its first invalid field.
  function reject(found) {
    const first = formOrder.find((name) => found[name])
    setErrors(found)
    if (!first) return
    if (found.birth_date) onBirthRefused(found.birth_date)
    if (step === 4 && first !== 'privacy_consent') setReturning(true)
    onStep(stepOf(first, applicationSections))
    setFocus({ name: first })
  }

  const cleaned = (names) => Object.fromEntries(names.map((name) => [name, cleanValue(name, values[name])]))

  function next(event) {
    event.preventDefault()
    setError('')
    const names = applicationSections
      .filter((section) => stepSections[step].includes(section.title))
      .flatMap((section) => section.fields.map((field) => field.name))
    const found = validateFields(names, values, barangays.items)
    if (Object.keys(found).length) {
      reject(found)
      return
    }
    // Mobile numbers stay as typed on screen; the separators are removed when sending.
    setValues((current) => ({
      ...current, ...cleaned(names.filter((name) => name.endsWith('middle_name'))),
    }))
    setErrors({})
    setReturning(false)
    onStep(returning ? 4 : step + 1)
  }

  // The application is already saved, so a failed file is reported and never blocks.
  async function sendChosen(states) {
    let current = states
    const problems = {}
    for (const { code, state } of states) {
      for (const file of state === 'accepted' ? [] : files[code] ?? []) {
        try {
          const { data } = await sendFile(documentUrl(assisted), code, file)
          current = data.documents
        } catch (failure) {
          problems[code] = failure.status ? failure.message : 'The file was not sent. Try again.'
        }
      }
    }
    return { documents: current, failed: problems }
  }

  // Opens the step that holds a reviewed section, at its first field.
  function editFromReview(target, name) {
    setError('')
    setReturning(true)
    onStep(target)
    setFocus({ name })
  }

  async function send(event) {
    event.preventDefault()
    setError('')
    const found = validateFields(fieldNames, values, barangays.items)
    const birth = birthProblem()
    if (birth) found.birth_date = birth
    if (!consent) found.privacy_consent = messages.consent
    const email = (values.email ?? '').trim()
    if (assisted && email && emailError(email)) found.guardian_email = emailError(email)
    if (assisted && !attested) found.guardian_attested = 'Confirm that the guardian is here and agrees.'
    if (Object.keys(found).length) {
      reject(found)
      return
    }
    setBusy(true)
    try {
      const body = {
        ...toSubmission(values, birthDate, privacyVersion, consent),
        ...(assisted && { guardian_email: email, guardian_attested: attested }),
      }
      const { data } = await postJson('/applications', body)
      const sent = await sendChosen(data.documents ?? [])
      setFailed(sent.failed)
      setFiles({})
      setResult({ ...data, documents: sent.documents })
      // The Teacher's device does not keep a family's answers.
      if (assisted) setValues(emptyApplication())
      onStep(5)
    } catch (failure) {
      if (assisted && (failure.status === 401 || failure.status === 403)) {
        setError('Not sent. Sign in again as a Teacher in another tab, then check that enrollment is open.')
      } else if (failure.status === 403) onClosed()
      // The typed answers stay while the guardian verifies again.
      else if (failure.status === 401) setReverify(true)
      else if (failure.status === 429) setError('Too many tries. Wait a while, then try again.')
      else if (failure.status === 400 && failure.fieldErrors) {
        if (failure.fieldErrors.privacy_consent) {
          setAccepted('stale')
          onNoticeChanged()
        }
        // The field already shows its own message.
        if (!Object.values(failure.fieldErrors).includes(failure.message)) setError(failure.message)
        reject(failure.fieldErrors)
      } else if (failure.status === 400 || failure.status === 503) setError(failure.message)
      else setError('The application was not sent. Try again.')
    } finally {
      setBusy(false)
    }
  }

  if (result) {
    return <ApplicationResult result={result} onAnother={onAnother} assisted={assisted} failed={failed} />
  }

  if (step === 0) return null

  if (!privacyVersion) {
    return (
      <div className="enrollment-application">
        <p role="alert">Applications cannot be sent yet. The Privacy Notice is not published.</p>
        <div className="enrollment__footer"><BackButton onClick={() => onStep(0)} /></div>
      </div>
    )
  }

  if (reverify) return <Verification onClosed={onClosed} onVerified={() => setReverify(false)} />

  if (step === 3) {
    return (
      <form
        key={step}
        className="enrollment-application enrollment-panel"
        onSubmit={(event) => {
          event.preventDefault()
          setReturning(false)
          onStep(4)
        }}
      >
        <DocumentStep documents={documents} files={files} onChange={setFiles} />
        <div className="enrollment__footer">
          <BackButton onClick={() => onStep(2)} />
          <Button type="submit" variant="ghost" className="enrollment__submit">
            Continue
            <ArrowRight aria-hidden="true" />
          </Button>
        </div>
      </form>
    )
  }

  if (step === 4) {
    return (
      <form key={step} className="enrollment-application enrollment-panel" onSubmit={send} noValidate>
        <ReviewSummary values={values} birthDate={birthDate} onEdit={editFromReview} />
        {documents.length > 0 && (
          <p>
            Documents chosen: {documents.filter(({ code }) => files[code]?.length).length} of{' '}
            {documents.length}. The rest are to follow.
          </p>
        )}
        <div className="enrollment-review__send">
          {assisted && (
            <Field className="enrollment-application__field">
              <FieldLabel htmlFor="application-guardian_email">Guardian’s email (optional)</FieldLabel>
              <Input
                id="application-guardian_email"
                type="email"
                autoComplete="off"
                value={values.email ?? ''}
                aria-invalid={errors.guardian_email ? true : undefined}
                aria-describedby={errors.guardian_email ? 'application-guardian_email-error' : 'application-guardian_email-hint'}
                onChange={(event) => {
                  change('email', event.target.value)
                  setErrors((current) => without(current, 'guardian_email'))
                }}
              />
              {errors.guardian_email && (
                <FieldError id="application-guardian_email-error" className="enrollment__error">{errors.guardian_email}</FieldError>
              )}
              <FieldDescription id="application-guardian_email-hint">
                Leave blank if the guardian has none. Do not enter your own.
              </FieldDescription>
            </Field>
          )}
          {noticeChanged && (
            <p role="status">The Privacy Notice changed. Read the current notice and accept it again.</p>
          )}
          <label className="enrollment-application__consent">
            <Checkbox
              id="application-privacy_consent"
              required
              checked={consent}
              aria-invalid={errors.privacy_consent ? true : undefined}
              aria-describedby={errors.privacy_consent ? 'application-privacy_consent-error' : undefined}
              onCheckedChange={(checked) => {
                setAccepted(checked ? privacyVersion : null)
                setErrors((current) => without(current, 'privacy_consent'))
              }}
            />
            <span>
              {assisted ? 'The guardian has read the' : 'I have read the'}{' '}
              <a href="/privacy-notice" target="_blank" rel="noreferrer">Privacy Notice (opens a new tab)</a>
              {' '}{assisted
                ? 'and consents to the use of this information for enrollment.'
                : 'and I consent to the use of this information for enrollment.'}
            </span>
          </label>
          {errors.privacy_consent && (
            <p id="application-privacy_consent-error" className="enrollment__error">{errors.privacy_consent}</p>
          )}
          {assisted && (
            <label className="enrollment-application__consent">
              <Checkbox
                id="application-guardian_attested"
                required
                checked={attested}
                aria-invalid={errors.guardian_attested ? true : undefined}
                aria-describedby={errors.guardian_attested ? 'application-guardian_attested-error' : undefined}
                onCheckedChange={(checked) => {
                  setAttested(checked === true)
                  setErrors((current) => without(current, 'guardian_attested'))
                }}
              />
              <span>The guardian is here with me, has reviewed this information and agrees to send it.</span>
            </label>
          )}
          {errors.guardian_attested && (
            <p id="application-guardian_attested-error" className="enrollment__error">{errors.guardian_attested}</p>
          )}
          {error && <p className="enrollment__error" role="alert">{error}</p>}
          <div className="enrollment__footer">
            <BackButton onClick={() => onStep(3)} />
            <Button type="submit" variant="ghost" className="enrollment__submit" disabled={busy}>
              <Send aria-hidden="true" />
              {busy ? 'Sending' : 'Send application'}
            </Button>
          </div>
        </div>
      </form>
    )
  }

  return (
    <form
      key={step}
      className="enrollment-application enrollment-panel"
      onSubmit={next}
      noValidate
    >
      {step === 1 && (
        <div className="enrollment__notice">
          <Info aria-hidden="true" />
          <div>
            <strong>Age Requirement</strong>
            <p>{ageRule} Date of birth entered: {formatDate(birthDate)}.</p>
          </div>
        </div>
      )}
      {applicationSections.filter((section) => stepSections[step].includes(section.title)).map((section) => (
        <fieldset key={section.title}>
          <legend>{section.title}</legend>
          <div className="enrollment-application__grid">
            {section.fields.map((field) => (
              <ApplicationField
                key={field.name}
                field={field}
                value={values[field.name] ?? ''}
                error={errors[field.name]}
                barangays={barangays}
                onChange={change}
              />
            ))}
          </div>
        </fieldset>
      ))}
      {Object.keys(errors).length > 0 && (
        <p className="enrollment__error" role="alert">Check the highlighted fields.</p>
      )}
      <div className="enrollment__footer">
        {!returning && <BackButton onClick={() => onStep(step - 1)} />}
        <Button type="submit" variant="ghost" className="enrollment__submit">
          {returning ? 'Back to review' : 'Continue'}
          <ArrowRight aria-hidden="true" />
        </Button>
      </div>
    </form>
  )
}
