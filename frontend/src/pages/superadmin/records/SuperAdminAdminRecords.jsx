import { useRef } from 'react'
import { buttonVariants } from '../../../components/ui/button.jsx'

const EMPTY_ADMINS = []

const PAGE_TITLES = {
  archived: 'Archived admin accounts',
  detail: 'Admin information',
}

const PAGE_DESCRIPTIONS = {
  archived: {
    preview: 'Review archived admin accounts in the local preview.',
    unavailable: 'Archived admin records are unavailable outside the local preview.',
  },
  detail: {
    preview: 'Read-only account details for this admin.',
    unavailable: 'Admin details are unavailable outside the local preview.',
  },
}

function showValue(value) {
  return value === null || value === undefined || value === ''
    ? 'Not provided'
    : String(value)
}

function getAdminName(admin, includeMiddleName = true) {
  const name = includeMiddleName
    ? [admin.first_name, admin.middle_name, admin.surname]
    : [admin.first_name, admin.surname]

  return name.filter(Boolean).join(' ') || 'Admin record'
}

function showCreatedDate(value) {
  return value ? String(value).slice(0, 10) : 'Not provided'
}

function Breadcrumb({ currentPage }) {
  return (
    <nav className="dashboard-breadcrumb" aria-label="Breadcrumb">
      <ol>
        <li><span>Super Admin</span></li>
        <li aria-current="page"><span>{currentPage}</span></li>
      </ol>
    </nav>
  )
}

function PreviewNotice() {
  return (
    <p className="alert alert-info superadmin-admin-records-preview" role="note">
      Local preview data. These fixed sample records are not live system data.
    </p>
  )
}

function UnavailableState({ view }) {
  return (
    <div className="alert alert-warning superadmin-admin-records-state" role="status">
      {PAGE_DESCRIPTIONS[view].unavailable}
    </div>
  )
}

function EmptyState({ heading, message }) {
  return (
    <div className="superadmin-admin-records-empty" role="status">
      <h2>{heading}</h2>
      <p>{message}</p>
    </div>
  )
}

function AdminTable({ admins }) {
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
      <p className="superadmin-admin-records-scroll-hint">
        If the table extends beyond the available width, focus it and use the
        left and right arrow keys to scroll.
      </p>
      <div
        ref={regionRef}
        className="superadmin-admin-records-table-region"
        role="region"
        tabIndex={0}
        aria-label="Archived admin accounts table. Use the left and right arrow keys to scroll horizontally."
        onKeyDown={handleScrollKeys}
      >
        <table className="table align-middle superadmin-admin-records-table">
          <caption className="visually-hidden">Archived admin accounts</caption>
          <thead>
            <tr>
              <th scope="col">ID</th>
              <th scope="col">Username</th>
              <th scope="col">Name</th>
              <th scope="col">Date created</th>
              <th scope="col" className="text-right">Details</th>
            </tr>
          </thead>
          <tbody>
            {admins.map((admin) => (
              <tr key={admin.id}>
                <td>{admin.id}</td>
                <td>{showValue(admin.username)}</td>
                <td>{getAdminName(admin, false)}</td>
                <td>{showCreatedDate(admin.created_at)}</td>
                <td className="text-right">
                  <a
                    className={buttonVariants({
                      variant: 'default',
                      size: 'sm',
                      className: 'superadmin-admin-records-details-link min-h-11',
                    })}
                    href={`/superadmin/view_admin/${admin.id}`}
                  >
                    View details
                  </a>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  )
}

function FieldGroup({ title, fields }) {
  const headingId = `admin-${title.toLowerCase().replaceAll(' ', '-')}`

  return (
    <section
      className="superadmin-admin-records-profile__group"
      aria-labelledby={headingId}
    >
      <h3 id={headingId}>{title}</h3>
      <dl>
        {fields.map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{showValue(value)}</dd>
          </div>
        ))}
      </dl>
    </section>
  )
}

function AdminDetails({ admin }) {
  return (
    <article className="superadmin-admin-records-profile">
      <header>
        <h2>{getAdminName(admin)}</h2>
        <p>Admin account</p>
      </header>
      <FieldGroup
        title="Personal details"
        fields={[
          ['First Name', admin.first_name],
          ['Middle Name', admin.middle_name],
          ['Surname', admin.surname],
          ['Birth Date', admin.birth_date],
          ['Age', admin.age],
          ['Gender', admin.gender],
        ]}
      />
      <FieldGroup
        title="Contact details"
        fields={[
          ['Mobile Number', admin.mobile],
          ['Email', admin.email],
        ]}
      />
      <FieldGroup
        title="Address"
        fields={[
          ['Barangay', admin.barangay],
          ['Street', admin.street],
        ]}
      />
    </article>
  )
}

export default function SuperAdminAdminRecords({ previewData, route }) {
  const hasPreview = previewData?.page === 'superadmin-admins'
  const admins = Array.isArray(previewData?.admins)
    ? previewData.admins
    : EMPTY_ADMINS
  const archivedAdmins = Array.isArray(previewData?.archivedAdmins)
    ? previewData.archivedAdmins
    : EMPTY_ADMINS
  const isArchived = route.view === 'archived'
  const title = PAGE_TITLES[route.view]
  const description = PAGE_DESCRIPTIONS[route.view].preview
  const admin = route.view === 'detail'
    ? [...admins, ...archivedAdmins].find(
      (record) => Number(record.id) === route.adminId,
    )
    : null

  return (
    <section
      className="superadmin-page superadmin-admin-records-page"
      aria-labelledby="admin-records-title"
    >
      <header className="page-header superadmin-admin-records-header">
        <Breadcrumb currentPage={title} />
        <div className="superadmin-admin-records-header__main">
          <div>
            <h1 id="admin-records-title">{title}</h1>
            {hasPreview && <p>{description}</p>}
          </div>
          <a
            className="btn btn-outline-primary"
            href="/super_admin/admins"
          >
            Back to admin accounts
          </a>
        </div>
      </header>

      {hasPreview && <PreviewNotice />}

      {!hasPreview && <UnavailableState view={route.view} />}

      {hasPreview && isArchived && (
        archivedAdmins.length ? (
          <AdminTable admins={archivedAdmins} />
        ) : (
          <EmptyState
            heading="No archived admin accounts in this preview"
            message="The local preview does not include archived admin records."
          />
        )
      )}

      {hasPreview && route.view === 'detail' && (
        admin ? (
          <AdminDetails admin={admin} />
        ) : (
          <EmptyState
            heading="Admin not included in this preview"
            message="This local preview has no record for the selected admin."
          />
        )
      )}
    </section>
  )
}
