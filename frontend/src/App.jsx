import { lazy, Suspense, useLayoutEffect, useState } from 'react'
import { AdminShell } from './components/AdminShell.jsx'
import { SuperAdminShell } from './components/SuperAdminShell.jsx'
import { StudentShell } from './components/StudentShell.jsx'
import { TeacherShell } from './components/TeacherShell.jsx'
import { readLoginPageData } from './features/loginPageData.js'
import { Toaster } from './components/ui/toast.jsx'
import { AuthLogin } from './pages/AuthLogin.jsx'
import { getGameMenu } from './features/gameMenus.js'
import { getRoundRoute } from './features/roundRoute.js'
import {
  getPortalShellRole,
  getApprovedPage,
} from './routes.js'

const MaintenanceModePage = lazy(() => import('./pages/MaintenanceModePage.jsx'))
const PrivacyNoticePage = lazy(() => import('./pages/PrivacyNotice.jsx'))
const GameMenu = lazy(() => import('./pages/GameMenu.jsx'))
const ColorRound = lazy(() => import('./pages/ColorRound.jsx'))
const ShapeRound = lazy(() => import('./pages/ShapeRound.jsx'))
const QuizRound = lazy(() => import('./pages/QuizRound.jsx'))
const LetterRound = lazy(() => import('./pages/LetterRound.jsx'))
const roundPages = { color: ColorRound, shape: ShapeRound, quiz: QuizRound, letter: LetterRound }

const pageComponents = {
  adminDashboard: lazy(() => import('./pages/AdminDashboard.jsx')),
  adminActivities: lazy(() => import('./pages/AdminActivities.jsx')),
  adminProfile: lazy(() => import('./pages/AdminProfile.jsx')),
  adminStudents: lazy(() => import('./pages/AdminStudents.jsx')),
  adminStudentDetail: lazy(() => import('./pages/AdminStudents.jsx')),
  adminReadUnavailable: lazy(
    () => import('./pages/AdminReadUnavailable.jsx'),
  ),
  adminTeachers: lazy(() => import('./pages/AdminTeachers.jsx')),
  teacherDashboard: lazy(() => import('./pages/TeacherDashboard.jsx')),
  teacherStudents: lazy(() => import('./pages/TeacherStudents.jsx')),
  teacherAttendanceCalendar: lazy(
    () => import('./pages/TeacherAttendanceCalendar.jsx'),
  ),
  teacherAttendanceDate: lazy(
    () => import('./pages/TeacherAttendanceDate.jsx'),
  ),
  teacherUnavailable: lazy(
    () => import('./pages/TeacherUnavailable.jsx'),
  ),
  teacherStudentDetail: lazy(
    () => import('./pages/TeacherStudentDetail.jsx'),
  ),
  studentDashboard: lazy(() => import('./pages/StudentDashboard.jsx')),
  dashboard: lazy(() => import('./pages/SuperAdminDashboard.jsx')),
  activityLog: lazy(() => import('./pages/SuperAdminActivityLog.jsx')),
  superadminSettings: lazy(() => import('./pages/SuperAdminSettings.jsx')),
  superadminMessages: lazy(() => import('./pages/SuperAdminMessages.jsx')),
  admins: lazy(() => import('./pages/AdminAccounts.jsx')),
  teachers: lazy(() => import('./pages/SuperAdminTeachers.jsx')),
  students: lazy(() => import('./pages/SuperAdminStudents.jsx')),
  adminRecords: lazy(() => import('./pages/SuperAdminAdminRecords.jsx')),
  gamified: lazy(() => import('./pages/SuperAdminGamified.jsx')),
  gamesActivities: lazy(
    () => import('./pages/SuperAdminGamesActivities.jsx'),
  ),
  superadminAnnouncements: lazy(
    () => import('./pages/SuperAdminAnnouncements.jsx'),
  ),
  announcements: lazy(() => import('./pages/Announcements.jsx')),
  helpFeedback: lazy(() => import('./pages/HelpFeedback.jsx')),
}

const pageLoadingMessages = {
  adminDashboard: 'Loading Admin dashboard.',
  adminActivities: 'Loading activity history.',
  adminProfile: 'Loading Admin profile.',
  adminStudents: 'Loading student records.',
  adminStudentDetail: 'Loading student details.',
  adminReadUnavailable: 'Loading Admin page.',
  adminTeachers: 'Loading teacher records.',
  teacherDashboard: 'Loading Teacher dashboard.',
  teacherStudents: 'Loading assigned students.',
  teacherAttendanceCalendar: 'Loading attendance calendar.',
  teacherAttendanceDate: 'Loading attendance records.',
  teacherUnavailable: 'Loading Teacher page.',
  teacherStudentDetail: 'Loading student details.',
  studentDashboard: 'Loading student information.',
  dashboard: 'Loading dashboard.',
  activityLog: 'Loading activity log.',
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
