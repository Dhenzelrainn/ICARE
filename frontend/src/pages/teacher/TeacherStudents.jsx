import { useState } from 'react'
import { TeacherPreviewState } from '../../components/teacher/TeacherPreview.jsx'
import './TeacherStudents.css'

function studentName(student) {
  return [student.first_name, student.last_name].filter(Boolean).join(' ')
}

export default function TeacherStudents({ previewData }) {
  const [searchInput, setSearchInput] = useState('')
  const [appliedSearch, setAppliedSearch] = useState('')

  if (previewData?.page !== 'teacher-students') {
    return (
      <section aria-labelledby="teacher-students-title">
        <header className="page-header">
          <h1 id="teacher-students-title">Assigned students</h1>
        </header>
        <TeacherPreviewState title="Roster data is unavailable" role="alert">
          {previewData?.message
            ?? 'Assigned student records are unavailable right now.'}
        </TeacherPreviewState>
      </section>
    )
  }

  if (previewData.state === 'error') {
    return (
      <section aria-labelledby="teacher-students-title">
        <header className="page-header">
          <h1 id="teacher-students-title">Assigned students</h1>
        </header>
        <TeacherPreviewState title="Roster data is unavailable" role="alert">
          {previewData.message
            ?? 'Assigned student records are unavailable right now.'}
        </TeacherPreviewState>
      </section>
    )
  }

  const students = Array.isArray(previewData.students)
    ? previewData.students
    : []
  const normalizedSearch = appliedSearch.toLocaleLowerCase()
  const filteredStudents = students.filter((student) =>
    studentName(student).toLocaleLowerCase().includes(normalizedSearch),
  )

  function submitSearch(event) {
    event.preventDefault()
    setAppliedSearch(searchInput.trim())
  }

  return (
    <section className="teacher-students-page" aria-labelledby="teacher-students-title">
      <header className="page-header">
        <p className="portal-page-kicker">Teaching</p>
        <h1 id="teacher-students-title">Assigned students</h1>
      </header>

      <form className="teacher-roster-search" onSubmit={submitSearch}>
        <div className="teacher-roster-search__field">
          <label className="form-label" htmlFor="teacher-student-search">
            Search by name
          </label>
          <input
            id="teacher-student-search"
            className="form-control"
            type="search"
            maxLength={100}
            value={searchInput}
            onChange={(event) => setSearchInput(event.target.value)}
          />
        </div>
        <button className="button button--primary" type="submit">
          Search students
        </button>
      </form>

      {students.length === 0 ? (
        <TeacherPreviewState title="No assigned students">
          No students are assigned to you for this date.
        </TeacherPreviewState>
      ) : filteredStudents.length === 0 ? (
        <TeacherPreviewState title="No matching students">
          No students match that name. Change the search and try again.
        </TeacherPreviewState>
      ) : (
        <div
          className="teacher-roster-table-region"
          role="region"
          aria-label="Assigned student records"
          tabIndex="0"
        >
          <table className="teacher-roster-table">
            <thead>
              <tr>
                <th scope="col">Student</th>
                <th scope="col" className="text-end">Details</th>
              </tr>
            </thead>
            <tbody>
              {filteredStudents.map((student) => (
                <tr key={student.id}>
                  <th scope="row">{studentName(student)}</th>
                  <td className="text-end">
                    <a
                      className="button button--secondary teacher-roster-link"
                      href={`/teacher/view_student/${encodeURIComponent(student.id)}`}
                    >
                      View student
                    </a>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
