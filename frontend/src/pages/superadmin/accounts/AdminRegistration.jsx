import { useEffect, useRef, useState } from 'react'
import { Info } from 'lucide-react'
import { Button } from '../../../components/ui/button.jsx'
import { Badge } from '../../../components/ui/badge.jsx'
import { RegistrationStepContent } from '../../../components/superadmin/accounts/RegistrationStepContent.jsx'
import {
  getAge,
  validateRegistrationStep,
} from '../../../features/superadmin/accounts/adminRegistration.js'
import { requestJson } from '../../../lib/api.js'

const stepNames = [
  'Personal details',
  'Address',
  'LGU / work details',
  'Account details',
  'Review',
]

const initialValues = {
  first_name: '',
  middle_name: '',
  surname: '',
  email: '',
  mobile: '',
  birth_date: '',
  gender: '',
  barangay: '',
  street: '',
  username: '',
  password: '',
  confirm_password: '',
}

function RegistrationBreadcrumb() {
  return (
    <nav className="dashboard-breadcrumb" aria-label="Breadcrumb">
      <ol>
        <li><a href="/super_admin/dashboard">Super Admin</a></li>
        <li aria-current="page"><span>Register Admin</span></li>
      </ol>
    </nav>
  )
}

function RegistrationStepper({ currentStep, completedSteps }) {
  return (
    <ol className="registration-stepper" aria-label="Registration steps">
      {stepNames.map((name, index) => {
        const step = index + 1
        const isCurrent = step === currentStep
        const isComplete = completedSteps.has(step)
        return (
          <li
            className={`${isCurrent ? 'is-current' : ''}${isComplete ? ' is-complete' : ''}`}
            data-step-indicator={step}
            aria-current={isCurrent ? 'step' : undefined}
            key={name}
          >
            <span className="registration-stepper__number">{step}</span>
            <span>{name}</span>
          </li>
        )
      })}
    </ol>
  )
}

function RegistrationSummary({ currentStep, completedSteps }) {
  return (
    <aside className="registration-summary" aria-labelledby="registration-summary-title">
      <header>
        <h2 id="registration-summary-title">Registration summary</h2>
        <p>Registration progress and status.</p>
      </header>
      <ol className="registration-summary__steps">
        {stepNames.map((name, index) => {
          const step = index + 1
          const isCurrent = step === currentStep
          const isComplete = completedSteps.has(step)
          const status = isComplete
            ? 'Complete'
            : isCurrent
              ? 'In progress'
              : 'Not started'

          return (
            <li
              className={`${isCurrent ? 'is-current' : ''}${isComplete ? ' is-complete' : ''}`}
              data-step-summary={step}
              key={name}
            >
              <span className="registration-summary__number">{step}</span>
              <span className="registration-summary__label">{name}</span>
              <Badge variant="outline" className="registration-summary__status">
                {status}
              </Badge>
            </li>
          )
        })}
      </ol>
      <p className="registration-summary__note">
        <Info aria-hidden="true" size={18} />
        <span>Review the details before leaving this preview.</span>
      </p>
    </aside>
  )
}

export default function AdminRegistration({ embedded = false, onCancel }) {
  const [currentStep, setCurrentStep] = useState(1)
  const [values, setValues] = useState(initialValues)
  const [errors, setErrors] = useState({})
  const [completedSteps, setCompletedSteps] = useState(() => new Set())
  const [barangays, setBarangays] = useState([])
  const [barangayStatus, setBarangayStatus] = useState('Loading barangays.')
  const [selectedPhoto, setSelectedPhoto] = useState(null)
  const [previewComplete, setPreviewComplete] = useState(false)
  const previewResultRef = useRef(null)

  useEffect(() => {
    const controller = new AbortController()

    requestJson('/superadmin/api/barangays', { signal: controller.signal })
      .then((result) => {
        if (!Array.isArray(result)) {
          throw new Error('The barangay list is unavailable.')
        }
        const options = [...new Set(result)]
          .filter((item) => typeof item === 'string' && item.trim())
          .map((item) => item.trim())
          .sort((first, second) => first.localeCompare(second))
        setBarangays(options)
        setBarangayStatus(
          options.length ? 'Barangay list loaded.' : 'No barangays are available.',
        )
      })
      .catch(() => {
        if (controller.signal.aborted) return
        setBarangays([])
        setBarangayStatus(
          'Barangay list could not be loaded. Refresh this page to try again.',
        )
      })

    return () => controller.abort()
  }, [])

  function focusStepHeading(step) {
    window.requestAnimationFrame(() => {
      document.getElementById(`registration-step-title-${step}`)?.focus()
    })
  }

  function updateCompletedStepsAfterEdit() {
    setCompletedSteps((current) => {
      const next = new Set(current)
      for (let step = currentStep; step <= stepNames.length; step += 1) {
        next.delete(step)
      }
      return next
    })
  }

  function handleFieldChange(event) {
    const { id, value } = event.currentTarget
    setValues((current) => ({ ...current, [id]: value }))
    setErrors((current) => {
      const next = { ...current }
      delete next[id]
      if (id === 'password' || id === 'confirm_password') {
        delete next.confirm_password
      }
      return next
    })
    updateCompletedStepsAfterEdit()
    setPreviewComplete(false)
  }

  function handlePhotoChange(event) {
    setSelectedPhoto(event.currentTarget.files?.[0] ?? null)
    updateCompletedStepsAfterEdit()
    setPreviewComplete(false)
  }

  function advanceStep() {
    const currentValues = {
      ...values,
      age: getAge(values.birth_date),
    }
    const nextErrors = validateRegistrationStep(currentStep, currentValues)
    setErrors(nextErrors)

    const firstInvalidField = Object.keys(nextErrors)[0]
    if (firstInvalidField) {
      document.getElementById(firstInvalidField)?.focus()
      return
    }

    setErrors({})
    setCompletedSteps((current) => new Set([...current, currentStep]))
    const nextStep = Math.min(stepNames.length, currentStep + 1)
    setCurrentStep(nextStep)
    setPreviewComplete(false)
    focusStepHeading(nextStep)
  }

  function goBack() {
    if (currentStep === 1) return
    const previousStep = currentStep - 1
    setCurrentStep(previousStep)
    setErrors({})
    setPreviewComplete(false)
    focusStepHeading(previousStep)
  }

  function finishPreview() {
    setCompletedSteps((current) => new Set([...current, currentStep]))
    setPreviewComplete(true)
    window.requestAnimationFrame(() => previewResultRef.current?.focus())
  }

  function handleSubmit(event) {
    event.preventDefault()
    if (currentStep === stepNames.length) {
      finishPreview()
    } else {
      advanceStep()
    }
  }

  function cancelRegistration() {
    if (onCancel) {
      onCancel()
    } else {
      window.location.assign('/super_admin/admins')
    }
  }

  const displayValues = {
    ...values,
    age: getAge(values.birth_date),
  }

  return (
    <div
      className={`superadmin-page admin-registration-page${embedded ? ' admin-registration-page--embedded' : ''}`}
    >
      {!embedded && <RegistrationBreadcrumb />}

      <header className="page-header admin-registration-header">
        {embedded
          ? <h2 id="registration-title">Register admin</h2>
          : <h1>Register admin</h1>}
        <p>Enter administrator details for a registration preview.</p>
      </header>

      <p className="registration-preview-notice" role="status">
        <Info aria-hidden="true" size={20} />
        <span>Preview mode. No account will be created.</span>
      </p>

      <div className="registration-layout">
        <section className="registration-workflow" aria-label="Admin registration">
          <RegistrationStepper
            currentStep={currentStep}
            completedSteps={completedSteps}
          />

          <div className="registration-mobile-progress">
            <p aria-live="polite">
              Step {currentStep} of {stepNames.length}: {stepNames[currentStep - 1]}
            </p>
            <div
              className="registration-progress-track"
              data-step={currentStep}
              role="progressbar"
              aria-label="Registration progress"
              aria-valuemin={1}
              aria-valuemax={stepNames.length}
              aria-valuenow={currentStep}
              aria-valuetext={`Step ${currentStep} of ${stepNames.length}: ${stepNames[currentStep - 1]}`}
            >
              <span />
            </div>
          </div>

          <form
            id="registration-preview-form"
            noValidate
            onSubmit={handleSubmit}
          >
            <div className="registration-card">
                <RegistrationStepContent
                  currentStep={currentStep}
                  values={displayValues}
                errors={errors}
                barangays={barangays}
                barangayStatus={barangayStatus}
                selectedPhoto={selectedPhoto}
                onChange={handleFieldChange}
                  onPhotoChange={handlePhotoChange}
                />

              <footer className="registration-actions">
                <Button
                  className="registration-button registration-button--secondary"
                  variant="outline"
                  type="button"
                  hidden={currentStep === 1}
                  onClick={goBack}
                >
                  Back
                </Button>
                {embedded ? (
                  <Button
                    className="registration-button registration-button--secondary registration-cancel"
                    variant="outline"
                    type="button"
                    onClick={cancelRegistration}
                  >
                    Cancel
                  </Button>
                ) : (
                  <a
                    className="registration-button registration-button--secondary registration-cancel"
                    href="/super_admin/admins"
                  >
                    Cancel
                  </a>
                )}
                {currentStep < stepNames.length ? (
                  <Button
                    className="registration-button registration-button--primary"
                    variant="default"
                    type="submit"
                  >
                    Next: {stepNames[currentStep]}
                  </Button>
                ) : (
                  <Button
                    className="registration-button registration-button--primary"
                    variant="default"
                    type="submit"
                  >
                    Preview registration
                  </Button>
                )}
              </footer>
            </div>
            <p
              className="registration-preview-result"
              ref={previewResultRef}
              role="status"
              aria-live="polite"
              tabIndex={-1}
              hidden={!previewComplete}
            >
              Preview complete. No account was created.
            </p>
          </form>
        </section>

        <RegistrationSummary
          currentStep={currentStep}
          completedSteps={completedSteps}
        />
      </div>
    </div>
  )
}
