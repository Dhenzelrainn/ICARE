import { Pencil } from 'lucide-react'
import { Button } from '../../components/ui/button.jsx'
import { formatDate } from '../../features/shared/enrollment.js'
import { displayMobile, fullName, sameMobile } from '../../features/shared/enrollmentReview.js'

function EditButton({ about, onClick }) {
  return (
    <Button type="button" variant="ghost" className="enrollment__back" onClick={onClick}>
      <Pencil aria-hidden="true" />
      Edit<span className="sr-only"> {about}</span>
    </Button>
  )
}

function Facts({ items }) {
  return (
    <dl>
      {items.map(([label, value, empty]) => (
        <div key={label}>
          <dt>{label}</dt>
          <dd className={value ? undefined : 'is-empty'}>{value || empty}</dd>
        </div>
      ))}
    </dl>
  )
}

function Contact({ role, name, relationship, mobile, note }) {
  return (
    <div className="enrollment-review__contact">
      <h4>{role}</h4>
      <p className="enrollment-review__name">{name}</p>
      <p>{relationship}</p>
      <p className="enrollment-review__phone">{displayMobile(mobile)}</p>
      {note && <p>{note}</p>}
    </div>
  )
}

// What the applicant is about to send, arranged the way they would check it.
export default function ReviewSummary({ values, birthDate, onEdit }) {
  return (
    <div className="enrollment-review">
      <section className="enrollment-review__tag" aria-labelledby="review-child">
        <header>
          <h3 id="review-child">
            {fullName(values.first_name, values.middle_name, values.last_name, values.suffix)}
          </h3>
          <EditButton about="child details" onClick={() => onEdit(1, 'first_name')} />
        </header>
        <Facts
          items={[
            ['Date of birth', formatDate(birthDate)],
            ['Sex', values.sex],
            ['Home address', [values.address_line, values.barangay].filter(Boolean).join(', ')],
          ]}
        />
      </section>

      <section aria-labelledby="review-contacts">
        <header>
          <h3 id="review-contacts">Who we call</h3>
          <EditButton about="guardian and emergency contact" onClick={() => onEdit(2, 'guardian_first_name')} />
        </header>
        <div className="enrollment-review__contacts">
          <Contact
            role="Guardian"
            name={fullName(
              values.guardian_first_name, values.guardian_middle_name,
              values.guardian_last_name, values.guardian_suffix,
            )}
            relationship={values.guardian_relationship}
            mobile={values.guardian_mobile}
          />
          <Contact
            role="In an emergency"
            name={values.emergency_name}
            relationship={values.emergency_relationship}
            mobile={values.emergency_mobile}
            note={sameMobile(values.guardian_mobile, values.emergency_mobile) ? 'Same phone number as guardian' : ''}
          />
        </div>
      </section>

      <section aria-labelledby="review-health">
        <header>
          <h3 id="review-health">Health and session</h3>
          <EditButton about="health and session" onClick={() => onEdit(1, 'allergies')} />
        </header>
        <Facts
          items={[
            ['Allergies', values.allergies?.trim(), 'Not provided'],
            ['Medical conditions', values.medical_conditions?.trim(), 'Not provided'],
            ['Preferred session', values.preferred_session, 'No preference'],
          ]}
        />
      </section>
    </div>
  )
}
