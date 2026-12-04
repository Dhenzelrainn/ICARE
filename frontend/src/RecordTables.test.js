import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import test from 'node:test'

const [
  tableComponent,
  studentRecords,
  appStyles,
  legacyStyles,
  adminStudentsStyles,
  adminTeachersStyles,
  teacherStudentsStyles,
  teacherAttendanceStyles,
  adminAccountsStyles,
] = await Promise.all([
  readFile(new URL('./components/ui/table.jsx', import.meta.url), 'utf8'),
  readFile(new URL('./components/superadmin/records/SuperAdminStudentRecords.jsx', import.meta.url), 'utf8'),
  readFile(new URL('./App.css', import.meta.url), 'utf8'),
  readFile(new URL('../../static/css/app.css', import.meta.url), 'utf8'),
  readFile(new URL('./pages/admin/students/AdminStudents.css', import.meta.url), 'utf8'),
  readFile(new URL('./pages/admin/teachers/AdminTeachers.css', import.meta.url), 'utf8'),
  readFile(new URL('./pages/teacher/TeacherStudents.css', import.meta.url), 'utf8'),
  readFile(new URL('./pages/teacher/TeacherAttendance.css', import.meta.url), 'utf8'),
  readFile(
    new URL('../../static/css/superadmin-admins.css', import.meta.url),
    'utf8',
  ),
])

test('shared shadcn Table supports content-sized columns and aligned density variants', () => {
  assert.match(tableComponent, /table-auto/)
  assert.match(tableComponent, /h-\[54px\]/)
  assert.match(tableComponent, /textAlign = "center"/)
  assert.match(tableComponent, /density = "default"/)
  assert.match(tableComponent, /return "text-center"/)
  assert.match(tableComponent, /if \(density === "compact"\) return "px-3 py-2"/)
  assert.match(tableComponent, /return "px-4 py-1"/)
  assert.match(tableComponent, /getTextAlignClass\(textAlign\)/)
  assert.match(tableComponent, /getDensityClasses\(density\)/)
  assert.doesNotMatch(tableComponent, /p-2 align-middle whitespace-nowrap/)
  assert.doesNotMatch(studentRecords, /<colgroup>/)
})

test('React and Flask record tables share the 54px row and cell spacing tokens', () => {
  assert.match(legacyStyles, /--record-table-row-height:\s*54px;/)
  assert.match(legacyStyles, /--record-table-cell-block-padding:\s*var\(--space-1\);/)
  assert.match(legacyStyles, /--record-table-cell-inline-padding:\s*var\(--space-4\);/)
  assert.match(legacyStyles, /:is\(\.table,\s*\.data-table\)[^{]*\{[^}]*text-align:\s*center;/)
  assert.match(appStyles, /var\(--record-table-row-height\)/)
  assert.match(appStyles, /vertical-align:\s*middle;/)
  assert.match(appStyles, /\.superadmin-students-table \.text-right/)

  for (const styles of [
    adminStudentsStyles,
    adminTeachersStyles,
    teacherStudentsStyles,
    teacherAttendanceStyles,
  ]) {
    assert.match(styles, /var\(--record-table-row-height\)/)
    assert.match(styles, /var\(--record-table-cell-block-padding\)\s+var\(--record-table-cell-inline-padding\)/)
  }

  assert.match(adminAccountsStyles, /var\(--record-table-row-height\)/)
  assert.match(adminAccountsStyles, /var\(--space-2\)\s+var\(--space-4\)/)
})

test('record tables size columns from their contents while the attendance calendar keeps equal days', () => {
  assert.match(appStyles, /table-layout:\s*auto;/)
  assert.doesNotMatch(
    teacherStudentsStyles,
    /\.teacher-roster-table\s*\{[^}]*table-layout:\s*fixed;/,
  )
  assert.doesNotMatch(
    teacherAttendanceStyles,
    /\.teacher-attendance-table\s*\{[^}]*table-layout:\s*fixed;/,
  )
  assert.match(
    teacherAttendanceStyles,
    /\.teacher-calendar-table\s*\{[^}]*table-layout:\s*fixed;/,
  )
})
