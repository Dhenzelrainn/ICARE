import { lazy, Suspense, useLayoutEffect, useState } from 'react'
import { AdminShell } from './components/admin/AdminShell.jsx'
import { SuperAdminShell } from './components/superadmin/SuperAdminShell.jsx'
import { StudentShell } from './components/student/StudentShell.jsx'
import { TeacherShell } from './components/teacher/TeacherShell.jsx'
import { readLoginPageData } from './features/shared/loginPageData.js'
import { Toaster } from './components/ui/toast.jsx'
import { AuthLogin } from './pages/shared/AuthLogin.jsx'
import { getGameMenu } from './features/games/gameMenus.js'
import { getRoundRoute } from './features/games/roundRoute.js'
import {
  getPortalShellRole,
  getApprovedPage,
} from './routes.js'

const MaintenanceModePage = lazy(() => import('./pages/shared/MaintenanceModePage.jsx'))
const EnrollmentPage = lazy(() => import('./pages/shared/Enrollment.jsx'))
const EnrollmentFollowUpPage = lazy(() => import('./pages/shared/EnrollmentFollowUp.jsx'))
const PrivacyNoticePage = lazy(() => import('./pages/shared/PrivacyNotice.jsx'))
const GameMenu = lazy(() => import('./pages/games/GameMenu.jsx'))
const ColorRound = lazy(() => import('./pages/games/ColorRound.jsx'))
const ShapeRound = lazy(() => import('./pages/games/ShapeRound.jsx'))
const QuizRound = lazy(() => import('./pages/games/QuizRound.jsx'))
const LetterRound = lazy(() => import('./pages/games/LetterRound.jsx'))
const roundPages = { color: ColorRound, shape: ShapeRound, quiz: QuizRound, letter: LetterRound }

const pageComponents = {
  adminDashboard: lazy(() => import('./pages/admin/dashboard/AdminDashboard.jsx')),
  adminActivities: lazy(() => import('./pages/admin/activities/AdminActivities.jsx')),
  adminProfile: lazy(() => import('./pages/admin/profile/AdminProfile.jsx')),
  adminStudents: lazy(() => import('./pages/admin/students/AdminStudents.jsx')),
  adminStudentDetail: lazy(() => import('./pages/admin/students/AdminStudents.jsx')),
  adminReadUnavailable: lazy(
    () => import('./pages/admin/unavailable/AdminReadUnavailable.jsx'),
  ),
  adminTeachers: lazy(() => import('./pages/admin/teachers/AdminTeachers.jsx')),
  adminEnrollment: lazy(() => import('./pages/admin/enrollment/AdminEnrollment.jsx')),
  teacherDashboard: lazy(() => import('./pages/teacher/TeacherDashboard.jsx')),
  teacherEnrollment: lazy(() => import('./pages/teacher/TeacherEnrollment.jsx')),
  teacherStudents: lazy(() => import('./pages/teacher/TeacherStudents.jsx')),
  teacherAttendanceCalendar: lazy(
    () => import('./pages/teacher/TeacherAttendanceCalendar.jsx'),
  ),
  teacherAttendanceDate: lazy(
    () => import('./pages/teacher/TeacherAttendanceDate.jsx'),
  ),
  teacherUnavailable: lazy(
    () => import('./pages/teacher/TeacherUnavailable.jsx'),
  ),
  teacherStudentDetail: lazy(
    () => import('./pages/teacher/TeacherStudentDetail.jsx'),
  ),
  studentDashboard: lazy(() => import('./pages/student/StudentDashboard.jsx')),
  dashboard: lazy(() => import('./pages/superadmin/dashboard/SuperAdminDashboard.jsx')),
  activityLog: lazy(() => import('./pages/superadmin/activity-log/SuperAdminActivityLog.jsx')),
  superadminAccount: lazy(() => import('./pages/superadmin/account/SuperAdminAccount.jsx')),
  superadminSettings: lazy(() => import('./pages/superadmin/settings/SuperAdminSettings.jsx')),
  superadminMessages: lazy(() => import('./pages/superadmin/messages/SuperAdminMessages.jsx')),
  admins: lazy(() => import('./pages/superadmin/accounts/AdminAccounts.jsx')),
  teachers: lazy(() => import('./pages/superadmin/records/SuperAdminTeachers.jsx')),
  students: lazy(() => import('./pages/superadmin/records/SuperAdminStudents.jsx')),
  adminRecords: lazy(() => import('./pages/superadmin/records/SuperAdminAdminRecords.jsx')),
  gamified: lazy(() => import('./pages/superadmin/games/SuperAdminGamified.jsx')),
  gamesActivities: lazy(
    () => import('./pages/superadmin/games/SuperAdminGamesActivities.jsx'),
  ),
  superadminAnnouncements: lazy(
    () => import('./pages/superadmin/announcements/SuperAdminAnnouncements.jsx'),
  ),
  announcements: lazy(() => import('./pages/shared/Announcements.jsx')),
  helpFeedback: lazy(() => import('./pages/shared/HelpFeedback.jsx')),
}

const pageLoadingMessages = {
  adminDashboard: 'Loading Admin dashboard.',
  adminActivities: 'Loading activity history.',
  adminProfile: 'Loading Admin profile.',
  adminStudents: 'Loading student records.',
  adminStudentDetail: 'Loading student details.',
  adminReadUnavailable: 'Loading Admin page.',
  adminTeachers: 'Loading teacher records.',
  adminEnrollment: 'Loading enrollment settings.',
  teacherDashboard: 'Loading Teacher dashboard.',
  teacherEnrollment: 'Loading enrollment.',
  teacherStudents: 'Loading assigned students.',
  teacherAttendanceCalendar: 'Loading attendance calendar.',
  teacherAttendanceDate: 'Loading attendance records.',
  teacherUnavailable: 'Loading Teacher page.',
  teacherStudentDetail: 'Loading student details.',
  studentDashboard: 'Loading student information.',
  dashboard: 'Loading dashboard.',
  activityLog: 'Loading activity log.',
  superadminAccount: 'Loading Account.',
  superadminSettings: 'Loading Settings.',
  superadminMessages: 'Loading Messages.',
  admins: 'Loading admin accounts.',
  teachers: 'Loading teacher records.',
  students: 'Loading student records.',
  adminRecords: 'Loading admin records.',
  gamified: 'Loading activity records.',
  gamesActivities: 'Loading game categories.',
  superadminAnnouncements: 'Loading announcements.',
  announcements: 'Loading announcements.',
  helpFeedback: 'Loading Help & Feedback.',
}

function readPreviewData(expectedPage) {
  const dataElement = document.getElementById('icare-preview-data')
  if (!dataElement) return null

  try {
    const value = JSON.parse(dataElement.textContent)
    return value?.page === expectedPage ? value : null
  } catch {
    return null
  }
}

function ApprovedPage({ route }) {
  const shellRole = route.role === 'portalAudience'
    ? getPortalShellRole(document.body.className)
    : route.role ?? 'superadmin'
  const [previewData] = useState(
    () => {
      if (route.page === 'dashboard') {
        return readPreviewData('superadmin-dashboard')
      }
      if (route.page === 'adminTeachers') {
        return readPreviewData('admin-teachers')
      }
      if (route.page === 'teachers') {
        return readPreviewData('superadmin-teachers')
      }
      if (route.page === 'students') {
        return readPreviewData('superadmin-students')
      }
      if (route.page === 'adminRecords') {
        return readPreviewData('superadmin-admins')
      }
      if (route.page === 'gamified') {
        return readPreviewData('superadmin-gamified')
      }
      if (route.page === 'teacherStudents') {
        return readPreviewData('teacher-students')
          ?? readPreviewData('teacher-unavailable')
      }
      if (route.page === 'teacherStudentDetail') {
        return readPreviewData('teacher-student-detail')
          ?? readPreviewData('teacher-unavailable')
      }
      if (route.page === 'teacherAttendanceCalendar') {
        return readPreviewData('teacher-attendance-calendar')
          ?? readPreviewData('teacher-unavailable')
      }
      if (route.page === 'teacherAttendanceDate') {
        return readPreviewData('teacher-attendance-date')
          ?? readPreviewData('teacher-unavailable')
      }
      if (route.page === 'teacherDashboard') {
        return readPreviewData('teacher-dashboard')
          ?? readPreviewData('teacher-unavailable')
      }
      if (route.page === 'teacherUnavailable') {
        return readPreviewData('teacher-unavailable')
      }
      if (route.page === 'studentDashboard') {
        return readPreviewData('student-dashboard')
      }
      return null
    },
  )

  useLayoutEffect(() => {
    document.title = route.title
    document.body.classList.toggle('admin-portal', shellRole === 'admin')
    document.body.classList.toggle('superadmin-portal', shellRole === 'superadmin')
    document.body.classList.toggle('teacher-portal', shellRole === 'teacher')
    document.body.classList.toggle('student-portal', shellRole === 'student')
    document.body.classList.toggle(
      'superadmin-dashboard',
      route.page === 'dashboard',
    )

    return () => document.body.classList.remove(
      'superadmin-dashboard',
      'admin-portal',
      'superadmin-portal',
      'teacher-portal',
      'student-portal',
    )
  }, [route, shellRole])

  const Page = pageComponents[route.page]
  const Shell = shellRole === 'admin'
    ? AdminShell
    : shellRole === 'teacher'
      ? TeacherShell
      : shellRole === 'student'
        ? StudentShell
        : shellRole === 'superadmin'
          ? SuperAdminShell
          : null

  if (!Shell) {
    return (
      <p className="role-page-loading" role="alert">
        This page is unavailable for the current role.
      </p>
    )
  }

  return (
    <Shell activePage={route.navPage ?? route.page}>
      {Page && (
        <Suspense
          fallback={(
            <p className="role-page-loading" role="status">
              {pageLoadingMessages[route.page]}
            </p>
          )}
        >
          <Page previewData={previewData} route={route} role={shellRole} />
        </Suspense>
      )}
    </Shell>
  )
}

function LoginPage({ route, loginData }) {
  useLayoutEffect(() => {
    document.title = route.title
    document.body.classList.remove(
      'superadmin-portal',
      'superadmin-dashboard',
      'role-shell',
    )
    document.body.classList.add('login-page')

    return () => document.body.classList.remove('login-page')
  }, [route.title])

  return (
    <AuthLogin
      csrfToken={loginData.csrfToken}
      messages={loginData.messages}
    />
  )
}

function App() {
  // The server answers 503 at the requested URL, so this wins over every route.
  const maintenance = readPreviewData('maintenance')
  if (maintenance) {
    return (
      <Suspense fallback={<p role="status">Loading maintenance notice.</p>}>
        <MaintenanceModePage {...maintenance} />
      </Suspense>
    )
  }

  const { pathname } = window.location
  const roundRoute = getRoundRoute(pathname)
  if (roundRoute) {
    const { page, ...props } = roundRoute
    const Round = roundPages[page]
    return (
      <Suspense fallback={<p role="status">Loading game round.</p>}>
        <Round {...props} />
      </Suspense>
    )
  }

  const gameMenu = getGameMenu(pathname)
  if (gameMenu) {
    return (
      <Suspense fallback={<p role="status">Loading Colors menu.</p>}>
        <GameMenu menu={gameMenu} />
      </Suspense>
    )
  }

  // A bad student id or date matches no route but still has the server's explanation.
  const route = getApprovedPage(pathname) ?? (readPreviewData('teacher-unavailable') && {
    page: 'teacherUnavailable',
    role: 'teacher',
    navPage: 'students',
    title: 'Page Unavailable | iCare Daycare',
  })
  if (!route) return null
  if (route.page === 'login') {
    const loginData = readLoginPageData()
    if (pathname === '/' && !loginData.csrfToken) {
      window.location.replace('/login')
      return null
    }
    return <LoginPage route={route} loginData={loginData} />
  }
  if (route.page === 'enrollmentFollowUp') {
    return (
      <Suspense fallback={<p role="status">Loading enrollment.</p>}>
        <EnrollmentFollowUpPage assisted={route.assisted} />
      </Suspense>
    )
  }
  if (route.page === 'enrollment') {
    return (
      <Suspense fallback={<p role="status">Loading enrollment.</p>}>
        <EnrollmentPage assisted={route.assisted} />
      </Suspense>
    )
  }
  if (route.page === 'privacyNotice') {
    return (
      <Suspense fallback={<p role="status">Loading the Privacy Notice.</p>}>
        <PrivacyNoticePage />
      </Suspense>
    )
  }
  return (
    <Toaster>
      <ApprovedPage route={route} />
    </Toaster>
  )
}

export default App
