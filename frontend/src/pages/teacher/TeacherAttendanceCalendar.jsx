import { TeacherPreviewState } from '../../components/teacher/TeacherPreview.jsx'
import './TeacherAttendance.css'

const weekdays = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']

function monthHref(month, year, offset) {
  let nextMonth = month + offset
  let nextYear = year

  if (nextMonth < 1) {
    nextMonth = 12
    nextYear -= 1
  } else if (nextMonth > 12) {
    nextMonth = 1
    nextYear += 1
  }

  return `/teacher/attendance/calendar?month=${nextMonth}&year=${nextYear}`
}

function dateLabel(value) {
  const date = new Date(`${value}T00:00:00Z`)
  if (Number.isNaN(date.getTime())) return 'Attendance date'

  return new Intl.DateTimeFormat('en', {
    day: '2-digit',
    month: 'long',
    timeZone: 'UTC',
    year: 'numeric',
  }).format(date)
}

export default function TeacherAttendanceCalendar({ previewData }) {
  const hasPreview = previewData?.page === 'teacher-attendance-calendar'

  if (!hasPreview || previewData.state === 'error') {
    return (
      <section
        className="teacher-attendance-calendar-page"
        aria-labelledby="teacher-attendance-calendar-title"
      >
        <header className="page-header">
          <h1 id="teacher-attendance-calendar-title">Attendance calendar</h1>
        </header>
        <TeacherPreviewState
          title="Attendance calendar unavailable"
          role="alert"
        >
          {previewData?.message
            ?? 'Attendance calendar data is unavailable right now.'}
        </TeacherPreviewState>
      </section>
    )
  }

  const weeks = Array.isArray(previewData.weeks) ? previewData.weeks : []
  const { month, monthName, year } = previewData

  return (
    <section
      className="teacher-attendance-calendar-page"
      aria-labelledby="teacher-attendance-calendar-title"
    >
      <header className="page-header">
        <p className="portal-page-kicker">Teaching</p>
        <h1 id="teacher-attendance-calendar-title">Attendance calendar</h1>
      </header>

      <nav className="teacher-calendar-navigation" aria-label="Calendar month">
        <a
          className="button button--secondary teacher-calendar-navigation__previous"
          href={monthHref(month, year, -1)}
          aria-label="Previous month"
        >
          Previous
        </a>
        <h2>{monthName} {year}</h2>
        <a
          className="button button--secondary teacher-calendar-navigation__next"
          href={monthHref(month, year, 1)}
          aria-label="Next month"
        >
          Next
        </a>
      </nav>

      {weeks.length === 0 ? (
        <TeacherPreviewState title="No calendar dates">
          There are no calendar dates for this month.
        </TeacherPreviewState>
      ) : (
        <div
          className="teacher-calendar-region"
          role="region"
          aria-label={`${monthName} ${year} attendance calendar`}
          tabIndex="0"
        >
          <table className="teacher-calendar-table">
            <caption className="visually-hidden">
              Attendance dates for {monthName} {year}
            </caption>
            <thead>
              <tr>
                {weekdays.map((weekday) => (
                  <th key={weekday} scope="col">{weekday}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {weeks.map((week, weekIndex) => (
                <tr key={`${year}-${month}-${weekIndex}`}>
                  {week.map((cell, dayIndex) => (
                    <td key={`${weekIndex}-${dayIndex}`}>
                      {cell && (
                        <a
                          className="teacher-calendar-day"
                          href={`/teacher/attendance/${cell.date}`}
                          aria-label={`Attendance for ${dateLabel(cell.date)}`}
                        >
                          {cell.day}
                        </a>
                      )}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
