import { useRef } from 'react'
import { Avatar, AvatarFallback } from '../../ui/avatar.jsx'
import { Badge } from '../../ui/badge.jsx'
import { buttonVariants } from '../../ui/button.jsx'
import { Card, CardContent, CardHeader } from '../../ui/card.jsx'
import {
  Table,
  TableBody,
  TableCaption,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '../../ui/table.jsx'
import { getStudentName, getStudentYear } from '../../../features/superadmin/records/superadminStudents.js'

function showValue(value) {
  return value === null || value === undefined || value === ''
    ? 'Not provided'
    : value
}

function showDate(value) {
  return value ? String(value).slice(0, 10) : 'Not provided'
}

function getStudentInitials(student) {
  return [student.first_name, student.last_name]
    .map((part) => String(part ?? '').trim().charAt(0))
    .filter(Boolean)
    .join('')
    .toUpperCase() || '?'
}

export function StudentTable({ students, archived = false }) {
  const regionRef = useRef(null)

  function handleScrollKeys(event) {
    const region = regionRef.current
    if (!region) return

    if (event.key === 'Home') {
      region.scrollLeft = 0
    } else if (event.key === 'End') {
      region.scrollLeft = region.scrollWidth
    } else if (event.key === 'ArrowLeft') {
      region.scrollLeft -= 80
    } else if (event.key === 'ArrowRight') {
      region.scrollLeft += 80
    } else {
      return
    }
    event.preventDefault()
  }

  return (
    <>
      <p className="superadmin-students-scroll-hint">
        If the table extends beyond the available width, focus it and use the
        left and right arrow keys to scroll.
      </p>
      <Table
        textAlign="left"
        className="admin-accounts-table superadmin-students-table"
        containerProps={{
          ref: regionRef,
          className: 'admin-accounts-table-region superadmin-students-table-region',
          role: 'region',
          tabIndex: 0,
          'aria-label': 'Student records table. Use the left and right arrow keys to scroll horizontally.',
          onKeyDown: handleScrollKeys,
        }}
      >
        <TableCaption className="visually-hidden">
          {archived ? 'Archived student records' : 'Student records'}
        </TableCaption>
        <TableHeader>
          <TableRow>
            <TableHead scope="col" textAlign="left" density="compact">
              ID
            </TableHead>
            <TableHead scope="col" textAlign="left" density="compact">
              Name
            </TableHead>
            <TableHead scope="col" textAlign="left" density="compact">
              Section
            </TableHead>
            <TableHead scope="col" textAlign="left" density="compact">
              Status
            </TableHead>
            <TableHead scope="col" textAlign="left" density="compact">
              Enrolled
            </TableHead>
            <TableHead scope="col" textAlign="left" density="compact">
              Graduated
            </TableHead>
            <TableHead scope="col" textAlign="right" density="compact">
              Details
            </TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {students.map((student) => (
            <TableRow key={student.id}>
              <TableCell textAlign="left" density="compact">
                {student.id}
              </TableCell>
              <TableCell textAlign="left" density="compact">
                {getStudentName(student) || 'Not provided'}
              </TableCell>
              <TableCell textAlign="left" density="compact">
                {showValue(student.section)}
              </TableCell>
              <TableCell textAlign="left" density="compact">
                <Badge
                  className={`superadmin-status ${
                    student.status === 'Active'
                      ? 'superadmin-status--success'
                      : 'superadmin-status--neutral'
                  }`}
                  variant="outline"
                >
                  {showValue(student.status)}
                </Badge>
              </TableCell>
              <TableCell textAlign="left" density="compact">
                {getStudentYear(student) || 'Not provided'}
              </TableCell>
              <TableCell textAlign="left" density="compact">
                {showDate(student.graduated_at)}
              </TableCell>
              <TableCell textAlign="right" density="compact">
                <a
                  className={buttonVariants({
                    variant: 'default',
                    size: 'sm',
                    className: 'superadmin-students-details-link min-h-11',
                  })}
                  href={`/superadmin/students/${student.id}`}
                >
                  View details
                </a>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </>
  )
}

function FieldGroup({ title, fields, className = '' }) {
  const headingId = `student-${title.toLowerCase().replaceAll(' ', '-')}`

  return (
    <section
      className={`superadmin-students-profile__group ${className}`.trim()}
      aria-labelledby={headingId}
    >
      <Card>
        <CardHeader>
          <h3 id={headingId}>{title}</h3>
        </CardHeader>
        <CardContent>
          <dl>
            {fields.map(([label, value]) => (
              <div key={label}>
                <dt>{label}</dt>
                <dd>{showValue(value)}</dd>
              </div>
            ))}
          </dl>
        </CardContent>
      </Card>
    </section>
  )
}

function parentFields(parent = {}, prefix) {
  const name = [
    parent[`${prefix}_first_name`],
    parent[`${prefix}_middle_name`],
    parent[`${prefix}_last_name`],
  ].filter(Boolean).join(' ')

  return [
    ['Name', name],
    ['Contact', parent[`${prefix}_contact`]],
    ['Occupation', parent[`${prefix}_occupation`]],
    [
      'Address',
      [parent[`${prefix}_street`], parent[`${prefix}_barangay`]]
        .filter(Boolean)
        .join(', '),
    ],
  ]
}

function FamilySection({ title, fields }) {
  const headingId = `student-family-${title.toLowerCase()}`

  return (
    <section
      className="superadmin-students-profile__family-section"
      aria-labelledby={headingId}
    >
      <h4 id={headingId}>{title}</h4>
      <dl>
        {fields.map(([label, value]) => (
          <div
            className={
              label === 'Name' || label === 'Address'
                ? 'superadmin-students-profile__family-field--wide'
                : undefined
            }
            key={label}
          >
            <dt>{label}</dt>
            <dd>{showValue(value)}</dd>
          </div>
        ))}
      </dl>
    </section>
  )
}

function FamilyDetails({ enrollment }) {
  return (
    <section
      className="superadmin-students-profile__group superadmin-students-profile__group--family"
      aria-labelledby="student-family-details"
    >
      <Card>
        <CardHeader>
          <h3 id="student-family-details">Family details</h3>
        </CardHeader>
        <CardContent>
          <div className="superadmin-students-profile__family">
            <FamilySection
              title="Mother"
              fields={parentFields(enrollment, 'mother')}
            />
            <FamilySection
              title="Father"
              fields={parentFields(enrollment, 'father')}
            />
            <FamilySection
              title="Guardian"
              fields={[
                [
                  'Name',
                  [
                    enrollment.guardian_first_name,
                    enrollment.guardian_middle_name,
                    enrollment.guardian_last_name,
                  ]
                    .filter(Boolean)
                    .join(' '),
                ],
                ['Contact', enrollment.guardian_contact],
                ['Occupation', enrollment.guardian_occupation],
              ]}
            />
          </div>
        </CardContent>
      </Card>
    </section>
  )
}

export function StudentDetails({ student }) {
  const enrollment = student.enrollment
  const name = getStudentName(student) || 'Student record'
  const basicFields = [
    ['First name', student.first_name],
    ['Last name', student.last_name],
    ['Gender', student.gender],
    ['Age', student.age],
    ['Section', student.section || 'Unassigned'],
  ]

  return (
    <article
      className="superadmin-students-profile"
      aria-labelledby="student-profile-name"
    >
      <Card className="superadmin-students-profile__summary">
        <CardContent
          className={`superadmin-students-profile__summary-content${
            student.enrolled_at
              ? ' superadmin-students-profile__summary-content--with-enrollment'
              : ''
          }`}
        >
          <div className="superadmin-students-profile__identity">
            <Avatar aria-hidden="true">
              <AvatarFallback>{getStudentInitials(student)}</AvatarFallback>
            </Avatar>
            <h2 id="student-profile-name">{name}</h2>
          </div>
          <dl
            className={`superadmin-students-profile__facts${
              student.enrolled_at
                ? ' superadmin-students-profile__facts--with-enrollment'
                : ''
            }`}
          >
            <div>
              <dt>Student ID</dt>
              <dd>{showValue(student.id)}</dd>
            </div>
            <div>
              <dt>Status</dt>
              <dd>
                <Badge
                  className={`superadmin-status ${
                    student.status === 'Active'
                      ? 'superadmin-status--success'
                      : 'superadmin-status--neutral'
                  }`}
                  variant="outline"
                >
                  {showValue(student.status)}
                </Badge>
              </dd>
            </div>
            {student.enrolled_at && (
              <div>
                <dt>Enrolled</dt>
                <dd>{showDate(student.enrolled_at)}</dd>
              </div>
            )}
          </dl>
        </CardContent>
      </Card>
      <div className="superadmin-students-profile__details-grid">
        <FieldGroup
          title="Basic information"
          fields={basicFields}
          className="superadmin-students-profile__group--basic"
        />
        {enrollment ? (
          <>
            <FieldGroup
              title="Enrollment details"
              fields={[
                ['Date applied', showDate(enrollment.date_applied)],
                ['Enrollment status', enrollment.status],
                ['Barangay', enrollment.barangay],
              ]}
              className="superadmin-students-profile__group--enrollment"
            />
            <FamilyDetails enrollment={enrollment} />
          </>
        ) : (
          <p className="superadmin-students-profile__unavailable">
            Enrollment and family details are not included in this preview.
          </p>
        )}
      </div>
    </article>
  )
}
