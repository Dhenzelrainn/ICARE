import { useRef } from 'react'
import {
  Table,
  TableBody,
  TableCaption,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '../../../components/ui/table.jsx'

const EMPTY_ACTIVITIES = []

function Breadcrumb() {
  return (
    <nav className="dashboard-breadcrumb" aria-label="Breadcrumb">
      <ol>
        <li><span>Super Admin</span></li>
        <li aria-current="page"><span>Activity records</span></li>
      </ol>
    </nav>
  )
}

function PreviewNotice() {
  return (
    <p className="alert alert-info superadmin-gamified-preview" role="note">
      Local preview data. These fixed sample records are not live system data.
    </p>
  )
}

function UnavailableState() {
  return (
    <div className="alert alert-warning superadmin-gamified-state" role="status">
      Student activity records are unavailable outside the local preview.
    </div>
  )
}

function EmptyState() {
  return (
    <div className="superadmin-gamified-empty" role="status">
      <h2>No activity records in this preview</h2>
      <p>The local preview does not include student activity records.</p>
    </div>
  )
}

function showValue(value) {
  return value === null || value === undefined || value === ''
    ? 'Not provided'
    : String(value)
}

function ActivityTable({ activities }) {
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
      <p className="superadmin-gamified-scroll-hint">
        If the table extends beyond the available width, focus it and use the
        left and right arrow keys to scroll.
      </p>
      <Table
        className="superadmin-gamified-table"
        containerProps={{
          ref: regionRef,
          className: 'superadmin-gamified-table-region',
          role: 'region',
          tabIndex: 0,
          'aria-label': 'Student activity records table. Use the left and right arrow keys to scroll horizontally.',
          onKeyDown: handleScrollKeys,
        }}
      >
        <TableCaption className="visually-hidden">Student activity records</TableCaption>
        <TableHeader>
          <TableRow>
            <TableHead scope="col">ID</TableHead>
            <TableHead scope="col">Student ID</TableHead>
            <TableHead scope="col">Activity</TableHead>
            <TableHead scope="col">Progress</TableHead>
            <TableHead scope="col">Score</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
            {activities.map((activity) => (
              <TableRow key={activity.id}>
                <TableCell>{showValue(activity.id)}</TableCell>
                <TableCell>{showValue(activity.student_id)}</TableCell>
                <TableCell>{showValue(activity.activity_name)}</TableCell>
                <TableCell>
                  {activity.progress === null
                    || activity.progress === undefined
                    || activity.progress === ''
                    ? 'Not provided'
                    : `${activity.progress}%`}
                </TableCell>
                <TableCell>{showValue(activity.score)}</TableCell>
              </TableRow>
            ))}
        </TableBody>
      </Table>
    </>
  )
}

export default function SuperAdminGamified({ previewData }) {
  const hasPreview = previewData?.page === 'superadmin-gamified'
  const activities = Array.isArray(previewData?.activities)
    ? previewData.activities
    : EMPTY_ACTIVITIES

  return (
    <section
      className="superadmin-page superadmin-gamified-page"
      aria-labelledby="activity-records-title"
    >
      <header className="page-header superadmin-gamified-header">
        <Breadcrumb />
        <div>
          <h1 id="activity-records-title">Student activity records</h1>
          {hasPreview && <p>Read-only progress and scores in the local preview.</p>}
        </div>
      </header>

      {hasPreview ? (
        <>
          <PreviewNotice />
          {activities.length
            ? <ActivityTable activities={activities} />
            : <EmptyState />}
        </>
      ) : (
        <UnavailableState />
      )}
    </section>
  )
}
