import assert from 'node:assert/strict'
import test from 'node:test'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { createServer } from 'vite'

const frontendRoot = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  '../../..',
)
const viteServer = await createServer({
  root: frontendRoot,
  configFile: path.join(frontendRoot, 'vite.config.js'),
  logLevel: 'silent',
  server: { middlewareMode: true },
})
const { default: TeacherAttendanceDate } = await viteServer.ssrLoadModule(
  '/src/pages/teacher/TeacherAttendanceDate.jsx',
)

test.after(async () => viteServer.close())

const attendanceDate = {
  page: 'teacher-attendance-date',
  date: '2026-10-01',
  students: [
    {
      id: 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
      first_name: 'Ava',
      last_name: 'Reyes',
      attendance_status: 'Present',
    },
  ],
  savedAttendance: [
    {
      student: { first_name: 'Ava', last_name: 'Reyes' },
      status: 'Present',
      recorded_at: '2026-10-01T08:30:00+08:00',
    },
  ],
}

test('Teacher attendance date shows server records and returns to the calendar', () => {
  const markup = renderToStaticMarkup(createElement(TeacherAttendanceDate, {
    previewData: attendanceDate,
  }))

  assert.match(markup, /<h1[^>]*>Attendance for October 01, 2026<\/h1>/)
  assert.match(markup, /Ava Reyes/)
  assert.match(markup, /Attendance status/)
  assert.match(markup, /Saved attendance/)
  assert.match(markup, /2026-10-01T08:30:00\+08:00/)
  assert.match(markup, /href="\/teacher\/attendance\/calendar"/)
  assert.doesNotMatch(markup, /<form/)
})

test('Teacher attendance date explains when assigned students have no saved records', () => {
  const markup = renderToStaticMarkup(createElement(TeacherAttendanceDate, {
    previewData: {
      ...attendanceDate,
      savedAttendance: [],
    },
  }))

  assert.match(markup, /No attendance records are available for this date/)
  assert.doesNotMatch(markup, /Saved attendance/)
})

test('Teacher attendance date has an empty state when no students are assigned', () => {
  const markup = renderToStaticMarkup(createElement(TeacherAttendanceDate, {
    previewData: {
      ...attendanceDate,
      students: [],
      savedAttendance: [],
    },
  }))

  assert.match(markup, /No students are assigned for this date/)
  assert.doesNotMatch(markup, /Attendance status/)
})

test('Teacher attendance date distinguishes unavailable and read-error states', () => {
  const unavailable = renderToStaticMarkup(
    createElement(TeacherAttendanceDate),
  )
  const error = renderToStaticMarkup(createElement(TeacherAttendanceDate, {
    previewData: {
      page: 'teacher-attendance-date',
      state: 'error',
      date: '2026-10-01',
      message: 'Attendance lookup failed.',
    },
  }))

  assert.match(unavailable, /Attendance records are unavailable right now/i)
  assert.match(unavailable, /role="alert"/)
  assert.match(error, /role="alert"/)
  assert.match(error, /Attendance lookup failed/)
})
