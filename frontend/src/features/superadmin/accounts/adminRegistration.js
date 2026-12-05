import { isMobile } from '../../shared/mobileNumber.js'

const requiredMessages = {
  first_name: 'First name is required.',
  surname: 'Surname is required.',
  email: 'Email address is required.',
  mobile: 'Mobile number is required.',
  birth_date: 'Birth date is required.',
  password: 'Password is required.',
  confirm_password: 'Confirm password is required.',
}

function localDateParts(date) {
  return {
    year: date.getFullYear(),
    month: date.getMonth() + 1,
    day: date.getDate(),
  }
}

function pad(value) {
  return String(value).padStart(2, '0')
}

export function getTodayInputValue(today = new Date()) {
  const { year, month, day } = localDateParts(today)
  return `${year}-${pad(month)}-${pad(day)}`
}

export function getAge(birthDateValue, today = new Date()) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(birthDateValue)) return ''

  const [year, month, day] = birthDateValue.split('-').map(Number)
  const birthDate = new Date(year, month - 1, day)
  if (
    birthDate.getFullYear() !== year
    || birthDate.getMonth() !== month - 1
    || birthDate.getDate() !== day
  ) {
    return ''
  }

  const todayParts = localDateParts(today)
  const birthParts = { year, month, day }
  if (
    birthParts.year > todayParts.year
    || (
      birthParts.year === todayParts.year
      && birthParts.month > todayParts.month
    )
    || (
      birthParts.year === todayParts.year
      && birthParts.month === todayParts.month
      && birthParts.day > todayParts.day
    )
  ) {
    return ''
  }

  let age = todayParts.year - birthParts.year
  if (
    todayParts.month < birthParts.month
    || (
      todayParts.month === birthParts.month
      && todayParts.day < birthParts.day
    )
  ) {
    age -= 1
  }
  return age
}

export function formatBirthDate(value) {
  if (!value) return 'Not provided'
  const [year, month, day] = value.split('-').map(Number)
  const date = new Date(year, month - 1, day)
  if (
    date.getFullYear() !== year
    || date.getMonth() !== month - 1
    || date.getDate() !== day
  ) {
    return value
  }

  return new Intl.DateTimeFormat('en-US', {
    year: 'numeric',
    month: 'long',
    day: 'numeric',
  }).format(date)
}

export function buildRegistrationReview(values, photoName = '') {
  const name = [values.first_name, values.middle_name, values.surname]
    .map((value) => value?.trim() ?? '')
    .filter(Boolean)
    .join(' ')

  return {
    personal: {
      name: name || 'Not provided',
      email: values.email?.trim() || 'Not provided',
      mobile: values.mobile?.trim() || 'Not provided',
      birthDate: formatBirthDate(values.birth_date),
      age: values.age === '' || values.age === undefined
        ? 'Not provided'
        : values.age,
      gender: values.gender || 'Not provided',
      photo: photoName || 'Not added',
    },
    address: {
      barangay: values.barangay || 'Not provided',
      street: values.street?.trim() || 'Not provided',
    },
    account: {
      username: values.username?.trim() || 'Not provided',
      password: 'Hidden for privacy',
    },
  }
}

export function validateRegistrationStep(step, values, today = new Date()) {
  const errors = {}

  if (step === 1) {
    for (const field of ['first_name', 'surname', 'email', 'mobile', 'birth_date']) {
      if (!values[field]?.trim()) {
        errors[field] = requiredMessages[field]
      }
    }

    if (values.email?.trim() && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(values.email.trim())) {
      errors.email = 'Enter a valid email address.'
    }
    if (values.mobile?.trim() && !isMobile(values.mobile.trim())) {
      errors.mobile = 'Enter a number starting with 09 (11 digits) or +63.'
    }
    if (values.birth_date && values.birth_date > getTodayInputValue(today)) {
      errors.birth_date = 'Birth date cannot be in the future.'
    }
    if (!values.gender) errors.gender = 'Select an option.'
  }

  if (step === 2 && !values.barangay) {
    errors.barangay = 'Select an option.'
  }

  if (step === 4) {
    if (!values.password) errors.password = requiredMessages.password
    if (!values.confirm_password) {
      errors.confirm_password = requiredMessages.confirm_password
    } else if (values.password !== values.confirm_password) {
      errors.confirm_password = 'Passwords must match.'
    }
  }

  return errors
}
