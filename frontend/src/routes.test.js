import assert from 'node:assert/strict'
import test from 'node:test'
import {
  getPortalShellRole,
  getApprovedPage,
} from './routes.js'

test('the public login paths resolve to the React login page', () => {
  assert.deepEqual(getApprovedPage('/'), {
    page: 'login',
    title: 'iCare Daycare | Login',
  })
  assert.deepEqual(getApprovedPage('/login'), {
    page: 'login',
    title: 'iCare Daycare | Login',
  })
})

test('the exact approved Admin document routes resolve to their React views', () => {
  assert.deepEqual(getApprovedPage('/admin_dashboard'), {
    page: 'adminDashboard',
    role: 'admin',
    navPage: 'dashboard',
    title: 'Admin Dashboard | iCare',
  })
  assert.deepEqual(getApprovedPage('/admin_activities'), {
    page: 'adminActivities',
    role: 'admin',
    navPage: 'activities',
    title: 'Activity History | iCare',
  })
  assert.deepEqual(getApprovedPage('/admin/profile'), {
    page: 'adminProfile',
    role: 'admin',
    navPage: 'profile',
    title: 'My profile | Admin | iCare',
  })
  assert.deepEqual(getApprovedPage('/admin_students'), {
    page: 'adminStudents',
    role: 'admin',
    navPage: 'students',
    title: 'Students | Admin | iCare',
  })
  assert.deepEqual(getApprovedPage('/admin_students_accounts'), {
    page: 'adminReadUnavailable',
    role: 'admin',
    navPage: 'studentAccounts',
    view: 'studentAccounts',
    title: 'Page unavailable | Admin | iCare',
  })
  assert.deepEqual(getApprovedPage('/admin_enrollment'), {
    page: 'adminReadUnavailable',
    role: 'admin',
    navPage: 'enrollment',
    view: 'enrollment',
    title: 'Page unavailable | Admin | iCare',
  })
  assert.deepEqual(getApprovedPage('/admin/view_enrollment/42'), {
    page: 'adminReadUnavailable',
    role: 'admin',
    navPage: 'enrollment',
    view: 'enrollmentDetail',
    enrollmentId: 42,
    title: 'Page unavailable | Admin | iCare',
  })
  assert.deepEqual(getApprovedPage('/admin/reports'), {
    page: 'adminReadUnavailable',
    role: 'admin',
    navPage: 'reports',
    view: 'reports',
    title: 'Page unavailable | Admin | iCare',
  })

  for (const path of [
    '/view_admin_student/123e4567-e89b-12d3-a456-426614174000',
    '/view_student/123e4567-e89b-12d3-a456-426614174000',
  ]) {
    assert.deepEqual(getApprovedPage(path), {
      page: 'adminStudentDetail',
      role: 'admin',
      navPage: 'students',
      studentId: '123e4567-e89b-12d3-a456-426614174000',
      title: 'Student details | Admin | iCare',
    })
  }
})

test('the exact Admin teacher record routes resolve to the Admin React page', () => {
  assert.deepEqual(getApprovedPage('/admin_teachers'), {
    page: 'adminTeachers',
    role: 'admin',
    navPage: 'teachers',
    view: 'active',
    title: 'Teachers | Admin | iCare',
  })
  assert.deepEqual(getApprovedPage('/admin/archived_teachers'), {
    page: 'adminTeachers',
    role: 'admin',
    navPage: 'teachers',
    view: 'archived',
    title: 'Archived Teachers | Admin | iCare',
  })
  assert.deepEqual(getApprovedPage('/view_teacher/7'), {
    page: 'adminTeachers',
    role: 'admin',
    navPage: 'teachers',
    view: 'detail',
    teacherId: 7,
    title: 'Teacher Profile | Admin | iCare',
  })
})

test('the exact Student dashboard route resolves to the Student React page', () => {
  assert.deepEqual(getApprovedPage('/Dashboard'), {
    page: 'studentDashboard',
    role: 'student',
    navPage: 'dashboard',
    title: 'Student Dashboard | iCare Daycare',
  })
  assert.equal(getApprovedPage('/dashboard'), null)
  assert.equal(getApprovedPage('/Dashboard/'), null)
})

test('Teacher dashboard maps to the Teacher React page without accepting path variants', () => {
  assert.deepEqual(getApprovedPage('/teacherdashboard'), {
    page: 'teacherDashboard',
    role: 'teacher',
    navPage: 'dashboard',
    title: 'Teacher Dashboard | iCare Daycare',
  })
  assert.equal(getApprovedPage('/teacherdashboard/'), null)
})

test('Teacher roster and student detail map to exact React pages', () => {
  const studentId = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'

  assert.deepEqual(getApprovedPage('/teacher/students'), {
    page: 'teacherStudents',
    role: 'teacher',
    navPage: 'students',
    title: 'Assigned Students | iCare Daycare',
  })
  assert.deepEqual(
    getApprovedPage(`/teacher/view_student/${studentId}`),
    {
      page: 'teacherStudentDetail',
      role: 'teacher',
      navPage: 'students',
      studentId,
      title: 'Student Details | iCare Daycare',
    },
  )
  assert.equal(getApprovedPage('/teacher/students/'), null)
  assert.equal(getApprovedPage('/teacher/view_student/'), null)
})

test('Teacher attendance calendar maps to its exact React page', () => {
  assert.deepEqual(getApprovedPage('/teacher/attendance/calendar'), {
    page: 'teacherAttendanceCalendar',
    role: 'teacher',
    navPage: 'attendance',
    title: 'Attendance Calendar | iCare Daycare',
  })
  assert.equal(getApprovedPage('/teacher/attendance/calendar/'), null)
})

test('Teacher attendance dates map to their exact React page', () => {
  assert.deepEqual(getApprovedPage('/teacher/attendance/2026-10-01'), {
    page: 'teacherAttendanceDate',
    role: 'teacher',
    navPage: 'attendance',
    selectedDate: '2026-10-01',
    title: 'Attendance Record | iCare Daycare',
  })
  assert.equal(getApprovedPage('/teacher/attendance/not-a-date'), null)
  assert.equal(getApprovedPage('/teacher/attendance/2026-10-01/'), null)
})

test('Teacher report and progress paths map to explicit unavailable pages', () => {
  assert.deepEqual(getApprovedPage('/teacher/reports'), {
    page: 'teacherUnavailable',
    role: 'teacher',
    navPage: 'reports',
    title: 'Page Unavailable | iCare Daycare',
    unavailableMessage: 'Report history is unavailable in the approved data model.',
  })
  assert.deepEqual(getApprovedPage('/teacher_Progress'), {
    page: 'teacherUnavailable',
    role: 'teacher',
    navPage: 'progress',
    title: 'Page Unavailable | iCare Daycare',
    unavailableMessage: 'Learning progress is unavailable because no learning-score data is modeled.',
  })
  assert.equal(getApprovedPage('/teacher/reports/'), null)
  assert.equal(getApprovedPage('/teacher_Progress/'), null)
})

test('the initial approved Super Admin paths resolve to React pages', () => {
  assert.deepEqual(getApprovedPage('/super_admin/dashboard'), {
    page: 'dashboard',
    title: 'Super Admin Dashboard | iCare',
  })
  assert.deepEqual(getApprovedPage('/super_admin/admins'), {
    page: 'admins',
    title: 'Admin Accounts | Super Admin | iCare',
  })
  assert.deepEqual(getApprovedPage('/super_admin/admins/register'), {
    page: 'admins',
    navPage: 'admins',
    registrationOpen: true,
    title: 'Admin Accounts | Super Admin | iCare',
  })
})

test('the exact Teachers routes resolve to the shared React page', () => {
  assert.deepEqual(getApprovedPage('/super_admin/teachers'), {
    page: 'teachers',
    view: 'active',
    title: 'Teachers | Super Admin | iCare',
  })
  assert.deepEqual(getApprovedPage('/superadmin/archived_teachers'), {
    page: 'teachers',
    view: 'archived',
    title: 'Archived Teachers | Super Admin | iCare',
  })
  assert.deepEqual(getApprovedPage('/superadmin/view_teacher/7'), {
    page: 'teachers',
    view: 'detail',
    teacherId: 7,
    title: 'Teacher information | Super Admin | iCare',
  })
  assert.deepEqual(
    getApprovedPage('/superadmin/view_teacher/123e4567-e89b-12d3-a456-426614174000'),
    {
      page: 'teachers',
      view: 'detail',
      teacherId: '123e4567-e89b-12d3-a456-426614174000',
      title: 'Teacher information | Super Admin | iCare',
    },
  )
})

test('the exact Students routes resolve to the shared React page', () => {
  assert.deepEqual(getApprovedPage('/super_admin/students'), {
    page: 'students',
    view: 'active',
    title: 'Students | Super Admin | iCare',
  })
  assert.deepEqual(getApprovedPage('/superadmin/students/archived'), {
    page: 'students',
    view: 'archived',
    title: 'Archived Students | Super Admin | iCare',
  })
  assert.deepEqual(getApprovedPage('/superadmin/students/24'), {
    page: 'students',
    view: 'detail',
    studentId: 24,
    title: 'Student information | Super Admin | iCare',
  })
})

test('the exact Admin archived and detail routes resolve to the records page', () => {
  assert.deepEqual(getApprovedPage('/superadmin/archived_admins'), {
    page: 'adminRecords',
    navPage: 'admins',
    view: 'archived',
    title: 'Archived Admins | Super Admin | iCare',
  })
  assert.deepEqual(getApprovedPage('/superadmin/view_admin/42'), {
    page: 'adminRecords',
    navPage: 'admins',
    view: 'detail',
    adminId: 42,
    title: 'Admin information | Super Admin | iCare',
  })
})

test('only the exact Super Admin Activity Log route resolves to its React page', () => {
  assert.deepEqual(getApprovedPage('/super_admin/activity-log'), {
    page: 'activityLog',
    title: 'Activity log | Super Admin | iCare',
  })
  assert.equal(getApprovedPage('/super_admin/activity-log/extra'), null)
})

test('only the exact Super Admin Account route resolves to its React page', () => {
  assert.deepEqual(getApprovedPage('/super_admin/account'), {
    page: 'superadminAccount',
    role: 'superadmin',
    navPage: 'account',
    title: 'Account | Super Admin | iCare',
  })
  assert.equal(getApprovedPage('/super_admin/account/'), null)
  assert.equal(getApprovedPage('/super_admin/account/photo'), null)
})

test('only the exact Super Admin Settings route resolves to its React page', () => {
  assert.deepEqual(getApprovedPage('/super_admin/settings'), {
    page: 'superadminSettings',
    role: 'superadmin',
    navPage: 'settings',
    title: 'Settings | Super Admin | iCare',
  })
  assert.equal(getApprovedPage('/super_admin/settings/'), null)
  assert.equal(getApprovedPage('/super_admin/settings/extra'), null)
  assert.equal(getApprovedPage('/super_admin/Settings'), null)
})

test('only the exact Super Admin Messages route resolves to its React page', () => {
  assert.deepEqual(getApprovedPage('/super_admin/messages'), {
    page: 'superadminMessages',
    role: 'superadmin',
    navPage: 'messages',
    title: 'Messages | Super Admin | iCare',
  })
  assert.equal(getApprovedPage('/super_admin/messages/'), null)
  assert.equal(getApprovedPage('/super_admin/messages/extra'), null)
})

test('the exact Activity Records route resolves to the React page', () => {
  assert.deepEqual(getApprovedPage('/super_admin/gamified'), {
    page: 'gamified',
    title: 'Activity Records | Super Admin | iCare',
  })
})

test('Games & Activities resolves only for its exact Super Admin route', () => {
  assert.deepEqual(getApprovedPage('/super_admin/games-activities'), {
    page: 'gamesActivities',
    role: 'superadmin',
    navPage: 'gamesActivities',
    title: 'Games & Activities | Super Admin | iCare',
  })

  for (const path of [
    '/super_admin/games-activities/',
    '/super_admin/games-activities/extra',
    '/super_admin/Games-Activities',
  ]) {
    assert.equal(getApprovedPage(path), null)
  }
})

test('shared audience documents resolve to the approved role shell destinations', () => {
  assert.deepEqual(getApprovedPage('/super_admin/announcements'), {
    page: 'superadminAnnouncements',
    role: 'superadmin',
    navPage: 'announcements',
    title: 'Announcements | Super Admin | iCare',
  })
  assert.deepEqual(getApprovedPage('/announcements'), {
    page: 'announcements',
    role: 'portalAudience',
    navPage: 'announcements',
    title: 'Announcements | iCare',
  })

  assert.deepEqual(getApprovedPage('/help-feedback'), {
    page: 'helpFeedback',
    role: 'portalAudience',
    navPage: 'helpFeedback',
    title: 'Help & Feedback | iCare',
  })

  assert.equal(getPortalShellRole('role-shell superadmin-portal'), 'superadmin')
  assert.equal(getPortalShellRole('role-shell admin-portal'), 'admin')
  assert.equal(getPortalShellRole('role-shell teacher-portal'), 'teacher')
  assert.equal(getPortalShellRole('role-shell student-portal'), 'student')
  assert.equal(getPortalShellRole('role-shell'), null)
})

test('other paths do not receive a React route fallback', () => {
  for (const path of [
    '/super_admin/admins/1',
    '/super_admin/admins/register/',
    '/super_admin/teachers/',
    '/superadmin/archived_teachers/',
    '/superadmin/view_teacher/abc',
    '/superadmin/view_teacher/123e4567-e89b-12d3-a456-42661417400',
    '/superadmin/view_teacher/123e4567-e89b-12d3-a456-426614174000/',
    '/superadmin/view_teacher/123e4567-e89b-12d3-a456-426614174000/extra',
    '/superadmin/view_teacher/7/',
    '/superadmin/view_teacher/-7',
    '/super_admin/students/',
    '/superadmin/students/archived/',
    '/superadmin/students/abc',
    '/superadmin/students/24/',
    '/superadmin/students/-24',
    '/superadmin/archived_admins/',
    '/login/',
    '/help-feedback/',
    '/help-feedback/extra',
    '/superadmin/view_admin/abc',
    '/superadmin/view_admin/42/',
    '/superadmin/view_admin/-42',
    '/superadmin/view_admin/42/extra',
    '/super_admin/gamified/',
    '/super_admin/gamified/extra',
    '/super_admin/messages/',
    '/super_admin/messages/extra',
    '/admin_dashboard/',
    '/admin_activities/',
    '/admin/profile/',
    '/admin_students/',
    '/admin_teachers/',
    '/admin/archived_teachers/',
    '/view_teacher/abc',
    '/view_teacher/-7',
    '/view_teacher/7/',
    '/view_teacher/7/extra',
    '/admin/profile/edit',
    '/admin_students_accounts/',
    '/admin_enrollment/',
    '/admin/view_enrollment/not-an-id',
    '/admin/view_enrollment/42/',
    '/admin/view_enrollment/42/extra',
    '/admin/reports/',
    '/view_admin_student/not-a-uuid',
    '/view_admin_student/123e4567-e89b-12d3-a456-426614174000/',
    '/view_student/123e4567-e89b-12d3-a456-426614174000/extra',
  ]) {
    assert.equal(getApprovedPage(path), null)
  }
})

test('retired Jinja Admin pages resolve to the unavailable React page', () => {
  for (const path of ['/admin/archived_students', '/admin_graduated_students', '/add_teacher_admin', '/admin_base']) {
    assert.equal(getApprovedPage(path)?.page, 'adminReadUnavailable', path)
  }
})

test('the Privacy Notice is one exact public route', () => {
  assert.deepEqual(getApprovedPage('/privacy-notice'), {
    page: 'privacyNotice',
    title: 'Privacy Notice | ICARE',
  })
  assert.equal(getApprovedPage('/privacy-notice/'), null)
  assert.equal(getApprovedPage('/privacy-notice/2'), null)
})
