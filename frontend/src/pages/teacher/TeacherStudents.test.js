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
const [{ default: TeacherStudents }, { default: TeacherStudentDetail }] =
  await Promise.all([
    viteServer.ssrLoadModule('/src/pages/teacher/TeacherStudents.jsx'),
    viteServer.ssrLoadModule('/src/pages/teacher/TeacherStudentDetail.jsx'),
  ])

test.after(async () => viteServer.close())

const studentId = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'
const student = {
  id: studentId,
  first_name: 'Ava',
  last_name: 'Reyes',
  created_at: '2026-10-01T08:30:00+00:00',
}

test('Teacher roster renders server records and links each student to details', () => {
  const markup = renderToStaticMarkup(createElement(TeacherStudents, {
    previewData: {
      page: 'teacher-students',
      students: [student],
    },
  }))

  assert.match(markup, /<h1[^>]*>Assigned students<\/h1>/)
  assert.match(markup, /Ava Reyes/)
  assert.match(markup, new RegExp(`/teacher/view_student/${studentId}`))
  assert.match(markup, /Search by name/)
})

test('Teacher roster gives an explicit empty state when the fixture list is empty', () => {
  const markup = renderToStaticMarkup(createElement(TeacherStudents, {
    previewData: {
      page: 'teacher-students',
      students: [],
    },
  }))

  assert.match(markup, /No students are assigned to you for this date/)
  assert.doesNotMatch(markup, /<table/)
})

test('Teacher roster explains when assigned-student data is unavailable', () => {
  const markup = renderToStaticMarkup(createElement(TeacherStudents))

  assert.match(markup, /Assigned student records are unavailable right now/i)
  assert.match(markup, /role="alert"/)
})

test('Teacher roster keeps read errors distinct from an empty roster', () => {
  const markup = renderToStaticMarkup(createElement(TeacherStudents, {
    previewData: {
      page: 'teacher-students',
      state: 'error',
      message: 'Roster lookup failed.',
    },
  }))

  assert.match(markup, /role="alert"/)
  assert.match(markup, /Roster lookup failed/)
  assert.doesNotMatch(markup, /No students are assigned/)
})

test('Teacher student detail shows the allowed fields and a route back to the roster', () => {
  const markup = renderToStaticMarkup(createElement(TeacherStudentDetail, {
    previewData: {
      page: 'teacher-student-detail',
      student,
    },
  }))

  assert.match(markup, /<h1[^>]*>Student details<\/h1>/)
  assert.match(markup, /Ava Reyes/)
  assert.match(markup, /October 01, 2026/)
  assert.match(markup, /href="\/teacher\/students"/)
})

test('Teacher student detail reports a missing fixture record without exposing other data', () => {
  const markup = renderToStaticMarkup(createElement(TeacherStudentDetail, {
    previewData: {
      page: 'teacher-student-detail',
      student: null,
    },
  }))

  assert.match(markup, /Student record not found/i)
  assert.match(markup, /href="\/teacher\/students"/)
})

test('Teacher student detail reports read errors distinctly from missing records', () => {
  const markup = renderToStaticMarkup(createElement(TeacherStudentDetail, {
    previewData: {
      page: 'teacher-student-detail',
      state: 'error',
      student: null,
      message: 'Student lookup failed.',
    },
  }))

  assert.match(markup, /role="alert"/)
  assert.match(markup, /Student lookup failed/)
  assert.doesNotMatch(markup, /Student record not found/)
})
