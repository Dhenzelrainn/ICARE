import { useEffect, useState } from 'react'
import { Button } from '../../../components/ui/button.jsx'
import { Input } from '../../../components/ui/input.jsx'
import { NativeSelect, NativeSelectOption } from '../../../components/ui/native-select.jsx'
import {
  Pagination, PaginationContent, PaginationItem, PaginationNext, PaginationPrevious,
} from '../../../components/ui/pagination.jsx'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '../../../components/ui/table.jsx'
import {
  choicesFor, filterApplications, methodLabels, noFilters, statusTone,
} from '../../../features/admin/enrollment/applicationFilters.js'
import { formatDate } from '../../../features/shared/enrollment.js'
import { applicationFields } from '../../../features/shared/enrollmentApplication.js'
import { paginateSuperAdminRecords } from '../../../features/superadmin/records/superadminRecords.js'
import { requestJson } from '../../../lib/api.js'
import EnrollmentDecision from './EnrollmentDecision.jsx'
import EnrollmentDocuments from './EnrollmentDocuments.jsx'

const applicationsPath = '/api/admin/enrollment/applications'
const submitted = new Intl.DateTimeFormat('en-PH', {
  dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Manila',
})

// Loads once per mount; a new key reloads.
function useAdminData(path) {
  const [state, setState] = useState({ data: null, error: '' })
  useEffect(() => {
    const controller = new AbortController()
    requestJson(path, { signal: controller.signal })
      .then(({ data }) => setState({ data, error: '' }))
      .catch((failure) => {
        if (!controller.signal.aborted) {
          setState({
            data: null,
            error: failure.status === 404
              ? failure.message
              : 'Applications are unavailable right now. Refresh the page.',
          })
        }
      })
    return () => controller.abort()
  }, [path])
  return state
}

const submittedDay = new Intl.DateTimeFormat('en-PH', { dateStyle: 'medium', timeZone: 'Asia/Manila' })
const submittedTime = new Intl.DateTimeFormat('en-PH', { timeStyle: 'short', timeZone: 'Asia/Manila' })
const filterFields = [
  ['year', 'school_year', 'Year', 'All years'],
  ['status', 'status', 'Status', 'All statuses'],
  ['program', 'program', 'Program', 'All programs'],
]
const columns = ['ID', 'Child', 'Program', 'Submitted', 'Method', 'Status', 'Documents', 'Actions']

const rowsPerPage = 10

export function ApplicationList({ applications, filters = noFilters, onFilters, page = 1, onPage, onOpen }) {
  if (applications.length === 0) {
    return <p>No applications yet. They appear here when a guardian sends one.</p>
  }
  const shown = filterApplications(applications, filters)
  const result = paginateSuperAdminRecords(shown, page, rowsPerPage)
  const totalPages = Math.max(1, Math.ceil(shown.length / rowsPerPage))
  const firstRow = (result.page - 1) * rowsPerPage + 1
  const goTo = (next) => (event) => {
    event.preventDefault()
    onPage(next)
  }
  const set = (name, value) => onFilters({ ...filters, [name]: value })
  const filtering = Object.values(filters).some(Boolean)
  return (
    <>
      <form role="search" className="enrollment-filters" onSubmit={(event) => event.preventDefault()}>
        <div className="enrollment-filters__search">
          <label htmlFor="applications-search">Search</label>
          <Input
            id="applications-search"
            type="search"
            placeholder="Child’s name or ID"
            value={filters.search}
            onChange={(event) => set('search', event.target.value)}
          />
        </div>
        {filterFields.map(([name, key, label, all]) => (
          <div key={name}>
            <label htmlFor={`applications-${name}`}>{label}</label>
            <NativeSelect
              id={`applications-${name}`}
              value={filters[name]}
              onChange={(event) => set(name, event.target.value)}
            >
              <NativeSelectOption value="">{all}</NativeSelectOption>
              {choicesFor(applications, key).map((choice) => (
                <NativeSelectOption key={choice} value={choice}>{choice}</NativeSelectOption>
              ))}
            </NativeSelect>
          </div>
        ))}
        <div>
          <label htmlFor="applications-method">Method</label>
          <NativeSelect
            id="applications-method"
            value={filters.method}
            onChange={(event) => set('method', event.target.value)}
          >
            <NativeSelectOption value="">All Methods</NativeSelectOption>
            {Object.entries(methodLabels).map(([value, label]) => (
              <NativeSelectOption key={value} value={value}>{label}</NativeSelectOption>
            ))}
          </NativeSelect>
        </div>
      </form>
      <div className="enrollment-queue__bar">
        <p className="enrollment-queue__count" role="status">
          Showing {totalPages > 1 ? `${firstRow} to ${firstRow + result.data.length - 1}` : shown.length}
          {' '}of {totalPages > 1 ? shown.length : applications.length} applications.
        </p>
        {filtering && (
          <Button type="button" variant="ghost" className="enrollment-settings__secondary" onClick={() => onFilters(noFilters)}>
            Clear filters
          </Button>
        )}
      </div>
      {shown.length === 0 ? (
        <p>No applications match this search and these filters.</p>
      ) : (
        <div className="enrollment-queue">
          <Table
            textAlign="left"
            containerProps={{ role: 'region', tabIndex: 0, 'aria-label': 'Enrollment applications table' }}
          >
            <TableHeader>
              <TableRow>
                {columns.map((column) => <TableHead key={column} textAlign="left" scope="col">{column}</TableHead>)}
              </TableRow>
            </TableHeader>
            <TableBody>
              {result.data.map((application) => (
                <TableRow key={application.id}>
                  <TableCell textAlign="left">{application.reference}</TableCell>
                  <TableCell textAlign="left">
                    <strong>{application.child_name}</strong>
                  </TableCell>
                  <TableCell textAlign="left">
                    {application.program}
                    <span className="enrollment-queue__sub">{application.school_year}</span>
                  </TableCell>
                  <TableCell textAlign="left">
                    {submittedDay.format(new Date(application.submitted_at))}
                    <span className="enrollment-queue__sub">{submittedTime.format(new Date(application.submitted_at))}</span>
                  </TableCell>
                  <TableCell textAlign="left">{methodLabels[application.enrollment_method]}</TableCell>
                  <TableCell textAlign="left">
                    <span className={`enrollment-status enrollment-status--${statusTone(application.status)}`}>
                      {application.status}
                    </span>
                  </TableCell>
                  <TableCell textAlign="left">
                    {[
                      application.documents_to_review > 0 && `${application.documents_to_review} to review`,
                      application.missing_documents > 0 && `${application.missing_documents} missing`,
                    ].filter(Boolean).join(', ') || 'Complete'}
                  </TableCell>
                  <TableCell textAlign="left">
                    <Button
                      type="button"
                      variant="ghost"
                      className="enrollment-settings__secondary"
                      onClick={() => onOpen(application.id)}
                    >
                      View<span className="sr-only"> {application.child_name}</span>
                    </Button>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
      {totalPages > 1 && (
        <Pagination className="enrollment-pager" aria-label="Application pages">
          <PaginationContent>
            <PaginationItem>
              <PaginationPrevious href="#" isDisabled={!result.hasPrevious} onClick={goTo(result.page - 1)} />
            </PaginationItem>
            <PaginationItem aria-current="page">
              Page {result.page} of {totalPages}
            </PaginationItem>
            <PaginationItem>
              <PaginationNext href="#" isDisabled={!result.hasNext} onClick={goTo(result.page + 1)} />
            </PaginationItem>
          </PaginationContent>
        </Pagination>
      )}
    </>
  )
}

const labels = Object.fromEntries(applicationFields.map((field) => [field.name, field.label]))

function Details({ title, rows }) {
  return (
    <section className="enrollment-record__group">
      <h3>{title}</h3>
      <dl>
        {rows.map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd className={value ? undefined : 'enrollment-record__empty'}>{value || 'Not given'}</dd>
          </div>
        ))}
      </dl>
    </section>
  )
}

function Requirements({ application }) {
  const checks = application.requirements.filter((requirement) => requirement.kind !== 'document')
  if (checks.length === 0) return null
  return (
    <section className="enrollment-detail__card">
      <h3>Requirements</h3>
      <ul className="enrollment-checks">
        {checks.map((requirement) => (
          <li key={requirement.label}>
            {requirement.label}
            <span className={`enrollment-status enrollment-status--${requirement.satisfied ? 'success' : 'neutral'}`}>
              {requirement.satisfied ? 'Done' : 'Not yet checked'}
            </span>
          </li>
        ))}
      </ul>
    </section>
  )
}

export function ApplicationDetail({ application }) {
  // The form's field names for the child's own name are stored with a child_ prefix.
  const rows = (names) => names.map((name) => [
    labels[name],
    application[name] ?? application[`child_${name}`],
  ])
  const name = [
    application.child_first_name, application.child_middle_name,
    application.child_last_name, application.child_suffix,
  ].filter(Boolean).join(' ')
  return (
    <>
      <div className="enrollment-detail__heading">
        <div>
          <h2>{name}</h2>
          <span className={`enrollment-status enrollment-status--${statusTone(application.status)}`}>
            {application.status}
          </span>
        </div>
        <p>
          {application.reference}. Sent {submitted.format(new Date(application.submitted_at))}.
        </p>
      </div>
      <div className="enrollment-detail__card enrollment-record">
        <Details
          title="Child"
          rows={[
            ['Date of birth', formatDate(application.child_birth_date)],
            [`Age on ${formatDate(application.age_cutoff_on)}`, `${application.age_months} months`],
            ['Program', `${application.program_name}, ${application.school_year}`],
            ...rows(['sex', 'address_line', 'barangay', 'preferred_session']),
          ]}
        />
        <Details
          title="Guardian"
          rows={[
            ['Guardian’s full name', application.guardian_name],
            ...rows(['guardian_relationship', 'guardian_mobile']),
            [
              application.enrollment_method === 'assisted_walk_in' ? 'Email (not verified)' : 'Verified email',
              application.guardian_email,
            ],
          ]}
        />
        <Details
          title="Emergency contact"
          rows={rows(['emergency_name', 'emergency_relationship', 'emergency_mobile'])}
        />
        <Details title="Health" rows={rows(['allergies', 'medical_conditions'])} />
        <Details
          title="Submission"
          rows={application.enrollment_method === 'assisted_walk_in'
            ? [
                ['Method', methodLabels.assisted_walk_in],
                ['Assisting teacher', application.assisted_by_name],
                ['Verification', 'Guardian present, confirmed by staff'],
                ['Verified', submitted.format(new Date(application.verified_at))],
              ]
            : [['Method', methodLabels.online], ['Verification', 'Email code']]}
        />
      </div>
    </>
  )
}

function Queue(props) {
  const { data, error } = useAdminData(applicationsPath)
  if (error) return <p className="enrollment-settings__error" role="alert">{error}</p>
  if (!data) return <p role="status">Loading applications.</p>
  return <ApplicationList applications={data.applications} {...props} />
}

function Loaded({ id, onDecided }) {
  const { data, error } = useAdminData(`${applicationsPath}/${id}`)
  if (error) return <p className="enrollment-settings__error" role="alert">{error}</p>
  if (!data) return <p role="status">Loading the application.</p>
  return (
    <div className="enrollment-detail">
      <ApplicationDetail application={data} />
      <EnrollmentDocuments application={data} onReviewed={onDecided} />
      <div className="enrollment-detail__rail">
        <Requirements application={data} />
        <EnrollmentDecision application={data} onDecided={onDecided} />
      </div>
    </div>
  )
}

// A decision reloads the application; the message says why when it was refused.
function Opened({ id }) {
  const [load, setLoad] = useState({ count: 0, message: '' })
  return (
    <>
      {load.message && <p className="enrollment-settings__error" role="alert">{load.message}</p>}
      <Loaded
        key={load.count}
        id={id}
        onDecided={(message) => setLoad(({ count }) => ({ count: count + 1, message }))}
      />
    </>
  )
}

export default function EnrollmentApplications() {
  const [openId, setOpenId] = useState(null)
  // Kept here so the filters are still set after viewing an application.
  const [filters, setFilters] = useState(noFilters)
  const [page, setPage] = useState(1)
  // A new search or filter starts from the first page.
  const changeFilters = (next) => {
    setFilters(next)
    setPage(1)
  }
  if (!openId) {
    return <Queue filters={filters} onFilters={changeFilters} page={page} onPage={setPage} onOpen={setOpenId} />
  }
  return (
    <>
      <button type="button" className="enrollment-settings__secondary" onClick={() => setOpenId(null)}>
        Back to applications
      </button>
      <Opened id={openId} />
    </>
  )
}
