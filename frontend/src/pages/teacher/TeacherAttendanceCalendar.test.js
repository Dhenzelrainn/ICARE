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
const { default: TeacherAttendanceCalendar } = await viteServer.ssrLoadModule(
  '/src/pages/teacher/TeacherAttendanceCalendar.jsx',
)

test.after(async () => viteServer.close())

const attendanceCalendar = {
  page: 'teacher-attendance-calendar',
  month: 10,
  monthName: 'October',
  year: 2026,
  weeks: [
    [
      null,
      null,
      null,
      null,
      { day: 1, date: '2026-10-01' },
      { day: 2, date: '2026-10-02' },
      { day: 3, date: '2026-10-03' },
    ],
  ],
}

test('Teacher attendance calendar renders server dates and keeps month links on route', () => {
  const markup = renderToStaticMarkup(createElement(TeacherAttendanceCalendar, {
    previewData: attendanceCalendar,
  }))

  assert.match(markup, /<h1[^>]*>Attendance calendar<\/h1>/)
  assert.match(markup, /October 2026/)
  assert.match(markup, /href="\/teacher\/attendance\/calendar\?month=9&amp;year=2026"/)
  assert.match(markup, /href="\/teacher\/attendance\/calendar\?month=11&amp;year=2026"/)
  assert.match(markup, /href="\/teacher\/attendance\/2026-10-01"/)
  assert.match(markup, /aria-label="Attendance for October 01, 2026"/)
  assert.equal((markup.match(/scope="col"/g) || []).length, 7)
})

test('Teacher attendance calendar changes year at month boundaries', () => {
  const markup = renderToStaticMarkup(createElement(TeacherAttendanceCalendar, {
    previewData: {
      ...attendanceCalendar,
      month: 1,
      monthName: 'January',
    },
  }))

  assert.match(markup, /href="\/teacher\/attendance\/calendar\?month=12&amp;year=2025"/)
  assert.match(markup, /href="\/teacher\/attendance\/calendar\?month=2&amp;year=2026"/)
})

test('Teacher attendance calendar distinguishes unavailable and read-error states', () => {
  const unavailable = renderToStaticMarkup(
    createElement(TeacherAttendanceCalendar),
  )
  const error = renderToStaticMarkup(createElement(TeacherAttendanceCalendar, {
    previewData: {
      page: 'teacher-attendance-calendar',
      state: 'error',
      message: 'Calendar lookup failed.',
    },
  }))

  assert.match(unavailable, /Attendance calendar data is unavailable right now/i)
  assert.match(unavailable, /role="alert"/)
  assert.match(error, /role="alert"/)
  assert.match(error, /Calendar lookup failed/)
})
