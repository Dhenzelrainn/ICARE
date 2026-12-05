import { useRef } from 'react'
import { Upload, UserRound } from 'lucide-react'
import { Avatar, AvatarFallback } from '../../ui/avatar.jsx'
import { Button } from '../../ui/button.jsx'
import {
  Field,
  FieldDescription,
  FieldError,
  FieldLabel,
} from '../../ui/field.jsx'
import { Input } from '../../ui/input.jsx'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '../../ui/select.jsx'
import {
  buildRegistrationReview,
  getTodayInputValue,
} from '../../../features/superadmin/accounts/adminRegistration.js'
import { formatInitial } from '../../../features/shared/middleInitial.js'
import { formatMobile, MOBILE_HINT, MOBILE_PATTERN } from '../../../features/shared/mobileNumber.js'

function createSelectChangeHandler(onChange, id) {
  return (value) => {
    onChange({ currentTarget: { id, value: value ?? '' } })
  }
}

function RegistrationField({
  id,
  label,
  required = false,
  optional = false,
  helper,
  error,
  wide = false,
  children,
}) {
  const describedBy = [
    error ? `${id}-error` : '',
    helper ? `${id}-hint` : '',
  ].filter(Boolean).join(' ') || undefined

  return (
    <Field
      className={`registration-field gap-0${wide ? ' registration-field--wide' : ''}`}
      data-invalid={error ? 'true' : undefined}
    >
      <FieldLabel htmlFor={id}>
        {label}
        {required && (
          <>
            {' '}
            <span className="registration-required" aria-hidden="true">*</span>
            <span className="visually-hidden"> required</span>
          </>
        )}
        {optional && <span className="registration-optional"> (optional)</span>}
      </FieldLabel>
      {children({
        id,
        'aria-invalid': error ? 'true' : undefined,
        'aria-describedby': describedBy,
        'aria-required': required ? 'true' : undefined,
      })}
      {error && (
        <FieldError
          className="registration-field__error"
          id={`${id}-error`}
          aria-live="polite"
        >
          {error}
        </FieldError>
      )}
      {helper && (
        <FieldDescription
          className="registration-field__hint"
          id={`${id}-hint`}
        >
          {helper}
        </FieldDescription>
      )}
    </Field>
  )
}

function StepHeading({ number, title, description }) {
  return (
    <header className="registration-step__header">
      <p className="registration-step__eyebrow">Step {number}</p>
      <h2
        id={`registration-step-title-${number}`}
        tabIndex={-1}
      >
        {title}
      </h2>
      <p>{description}</p>
    </header>
  )
}

function PersonalDetails({ values, errors, selectedPhoto, onChange, onPhotoChange }) {
  const photoInputRef = useRef(null)

  return (
    <>
      <RegistrationField
        id="first_name"
        label="First name"
        required
        error={errors.first_name}
      >
        {(fieldProps) => (
          <Input
            {...fieldProps}
            className="registration-input"
            type="text"
            autoComplete="given-name"
            required
            value={values.first_name}
            onChange={onChange}
          />
        )}
      </RegistrationField>

      <RegistrationField
        id="middle_name"
        label="Middle initial"
        optional
      >
        {(fieldProps) => (
          <Input
            {...fieldProps}
            className="registration-input"
            type="text"
            autoComplete="additional-name"
            value={values.middle_name}
            maxLength={3}
            onChange={(event) => onChange({ currentTarget: {
              id: 'middle_name',
              value: formatInitial(event.currentTarget.value, values.middle_name),
            } })}
          />
        )}
      </RegistrationField>

      <RegistrationField
        id="surname"
        label="Surname"
        required
        error={errors.surname}
      >
        {(fieldProps) => (
          <Input
            {...fieldProps}
            className="registration-input"
            type="text"
            autoComplete="family-name"
            required
            value={values.surname}
            onChange={onChange}
          />
        )}
      </RegistrationField>

      <RegistrationField
        id="email"
        label="Email address"
        required
        error={errors.email}
      >
        {(fieldProps) => (
          <Input
            {...fieldProps}
            className="registration-input"
            type="email"
            autoComplete="email"
            placeholder="name@example.com"
            required
            value={values.email}
            onChange={onChange}
          />
        )}
      </RegistrationField>

      <RegistrationField
        id="mobile"
        label="Mobile number"
        required
        error={errors.mobile}
        helper={MOBILE_HINT}
      >
        {(fieldProps) => (
          <Input
            {...fieldProps}
            className="registration-input"
            type="tel"
            autoComplete="tel"
            inputMode="tel"
            pattern={MOBILE_PATTERN}
            required
            value={values.mobile}
            onChange={(event) => onChange({ currentTarget: {
              id: 'mobile',
              value: formatMobile(event.currentTarget.value),
            } })}
          />
        )}
      </RegistrationField>

      <RegistrationField
        id="birth_date"
        label="Birth date"
        required
        error={errors.birth_date}
        helper="Age is calculated from the birth date."
      >
        {(fieldProps) => (
          <Input
            {...fieldProps}
            className="registration-input"
            type="date"
            autoComplete="bday"
            max={getTodayInputValue()}
            required
            value={values.birth_date}
            onChange={onChange}
          />
        )}
      </RegistrationField>

      <RegistrationField
        id="age"
        label="Age"
      >
        {(fieldProps) => (
          <Input
            {...fieldProps}
            className="registration-input"
            type="number"
            readOnly
            value={values.age}
          />
        )}
      </RegistrationField>

      <RegistrationField
        id="gender"
        label="Gender"
        required
        error={errors.gender}
      >
        {(fieldProps) => (
          <Select
            value={values.gender || null}
            onValueChange={createSelectChangeHandler(onChange, fieldProps.id)}
          >
            <SelectTrigger
              {...fieldProps}
              className="registration-select-trigger"
            >
              <SelectValue placeholder="Select gender" />
            </SelectTrigger>
            <SelectContent className="registration-select-content">
              <SelectItem value="Male">Male</SelectItem>
              <SelectItem value="Female">Female</SelectItem>
              <SelectItem value="Other">Other</SelectItem>
            </SelectContent>
          </Select>
        )}
      </RegistrationField>

      <RegistrationField
        id="profile_image"
        label="Profile photo"
        optional
        wide
        helper="The image stays in this preview and will not be uploaded."
      >
        {(fieldProps) => (
          <div className="registration-photo">
            <Avatar className="registration-photo__avatar" aria-hidden="true">
              <AvatarFallback>
                <UserRound size={24} />
              </AvatarFallback>
            </Avatar>
            <div className="registration-photo__content">
              <Button
                className="registration-photo__button"
                variant="outline"
                type="button"
                aria-describedby={fieldProps['aria-describedby']}
                aria-controls={fieldProps.id}
                onClick={() => photoInputRef.current?.click()}
              >
                <Upload size={16} aria-hidden="true" />
                Upload photo
              </Button>
              {selectedPhoto && (
                <span className="registration-photo__name">
                  {selectedPhoto.name}
                </span>
              )}
            </div>
            <Input
              {...fieldProps}
              ref={photoInputRef}
              className="registration-input registration-photo__input"
              type="file"
              accept="image/*"
              tabIndex={-1}
              onChange={onPhotoChange}
            />
          </div>
        )}
      </RegistrationField>
    </>
  )
}

function AddressDetails({ values, errors, barangays, barangayStatus, onChange }) {
  return (
    <>
      <RegistrationField
        id="barangay"
        label="Barangay"
        required
        error={errors.barangay}
        helper={barangayStatus}
      >
        {(fieldProps) => (
          <Select
            value={values.barangay || null}
            onValueChange={createSelectChangeHandler(onChange, fieldProps.id)}
          >
            <SelectTrigger
              {...fieldProps}
              className="registration-select-trigger"
            >
              <SelectValue
                placeholder={
                  barangays.length ? 'Select barangay' : 'Barangay list unavailable'
                }
              />
            </SelectTrigger>
            <SelectContent className="registration-select-content">
              {barangays.map((barangay) => (
                <SelectItem key={barangay} value={barangay}>
                  {barangay}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        )}
      </RegistrationField>

      <RegistrationField
        id="street"
        label="Street address, building, or house number"
        wide
      >
        {(fieldProps) => (
          <Input
            {...fieldProps}
            className="registration-input"
            type="text"
            autoComplete="street-address"
            value={values.street}
            onChange={onChange}
          />
        )}
      </RegistrationField>
    </>
  )
}

function WorkDetails() {
  return (
    <div className="registration-work-details">
      <dl>
        <div>
          <dt>Account role</dt>
          <dd>Admin</dd>
        </div>
      </dl>
      <p>
        No municipality, office, position, or daycare-assignment field is part of this
        preview. The current registration flow has no supported selection for those
        details.
      </p>
    </div>
  )
}

function AccountDetails({ values, errors, onChange }) {
  return (
    <div className="registration-grid">
      <RegistrationField id="username" label="Username">
        {(fieldProps) => (
          <Input
            {...fieldProps}
            className="registration-input"
            type="text"
            autoComplete="username"
            placeholder="Choose a username"
            value={values.username}
            onChange={onChange}
          />
        )}
      </RegistrationField>

      <RegistrationField
        id="password"
        label="Password"
        required
        error={errors.password}
      >
        {(fieldProps) => (
          <Input
            {...fieldProps}
            className="registration-input"
            type="password"
            autoComplete="new-password"
            required
            value={values.password}
            onChange={onChange}
          />
        )}
      </RegistrationField>

      <RegistrationField
        id="confirm_password"
        label="Confirm password"
        required
        error={errors.confirm_password}
      >
        {(fieldProps) => (
          <Input
            {...fieldProps}
            className="registration-input"
            type="password"
            autoComplete="new-password"
            required
            value={values.confirm_password}
            onChange={onChange}
          />
        )}
      </RegistrationField>
    </div>
  )
}

function ReviewRow({ label, children }) {
  return (
    <div>
      <dt>{label}</dt>
      <dd>{children || 'Not provided'}</dd>
    </div>
  )
}

function ReviewDetails({ review }) {
  return (
    <div className="registration-review">
      <section aria-labelledby="review-personal-title">
        <h3 id="review-personal-title">Personal details</h3>
        <dl>
          <ReviewRow label="Name">{review.personal.name}</ReviewRow>
          <ReviewRow label="Email address">{review.personal.email}</ReviewRow>
          <ReviewRow label="Mobile number">{review.personal.mobile}</ReviewRow>
          <ReviewRow label="Birth date">{review.personal.birthDate}</ReviewRow>
          <ReviewRow label="Age">{review.personal.age}</ReviewRow>
          <ReviewRow label="Gender">{review.personal.gender}</ReviewRow>
          <ReviewRow label="Profile photo">{review.personal.photo}</ReviewRow>
        </dl>
      </section>

      <section aria-labelledby="review-address-title">
        <h3 id="review-address-title">Address</h3>
        <dl>
          <ReviewRow label="Barangay">{review.address.barangay}</ReviewRow>
          <ReviewRow label="Street address">{review.address.street}</ReviewRow>
        </dl>
      </section>

      <section aria-labelledby="review-work-title">
        <h3 id="review-work-title">LGU / work details</h3>
        <dl>
          <ReviewRow label="Account role">Admin</ReviewRow>
        </dl>
        <p>No separate work-assignment details are collected in this preview.</p>
      </section>

      <section aria-labelledby="review-account-title">
        <h3 id="review-account-title">Account details</h3>
        <dl>
          <ReviewRow label="Username">{review.account.username}</ReviewRow>
          <ReviewRow label="Password">{review.account.password}</ReviewRow>
        </dl>
      </section>
    </div>
  )
}

export function RegistrationStepContent({
  currentStep,
  values,
  errors,
  barangays,
  barangayStatus,
  selectedPhoto,
  onChange,
  onPhotoChange,
}) {
  const review = buildRegistrationReview(values, selectedPhoto?.name)
  const steps = [
    {
      number: 1,
      title: 'Personal details',
      description: 'Enter the administrator’s personal and contact details.',
      content: (
        <div className="registration-grid">
          <PersonalDetails
            values={values}
            errors={errors}
            selectedPhoto={selectedPhoto}
            onChange={onChange}
            onPhotoChange={onPhotoChange}
          />
        </div>
      ),
    },
    {
      number: 2,
      title: 'Address',
      description: 'Use the address fields from the existing registration form.',
      content: (
        <div className="registration-grid">
          <AddressDetails
            values={values}
            errors={errors}
            barangays={barangays}
            barangayStatus={barangayStatus}
            onChange={onChange}
          />
        </div>
      ),
    },
    {
      number: 3,
      title: 'LGU / work details',
      description: 'This registration flow does not collect separate LGU or office details.',
      content: <WorkDetails />,
    },
    {
      number: 4,
      title: 'Account details',
      description: 'Choose the sign-in details used by the existing account form.',
      content: <AccountDetails values={values} errors={errors} onChange={onChange} />,
    },
    {
      number: 5,
      title: 'Review',
      description: 'Check the details entered in this preview.',
      content: <ReviewDetails review={review} />,
    },
  ]

  return steps.map((step) => (
    <section
      className="registration-step"
      id={`registration-step-${step.number}`}
      data-step-panel={step.number}
      aria-labelledby={`registration-step-title-${step.number}`}
      hidden={currentStep !== step.number}
      key={step.number}
    >
      <StepHeading
        number={step.number}
        title={step.title}
        description={step.description}
      />
      <div className="registration-fields">{step.content}</div>
    </section>
  ))
}
