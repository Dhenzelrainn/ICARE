const approvedPages = new Map([
  ['/', { page: 'login', title: 'iCare Daycare | Login' }],
  ['/login', { page: 'login', title: 'iCare Daycare | Login' }],
  ['/enroll', { page: 'enrollment', title: 'Daycare Enrollment | iCare' }],
  ['/enroll/assisted', { page: 'enrollment', assisted: true, title: 'Assisted Enrollment | iCare' }],
  ['/enroll/follow-up', { page: 'enrollmentFollowUp', title: 'Send Documents | iCare' }],
  ['/enroll/assisted/follow-up', { page: 'enrollmentFollowUp', assisted: true, title: 'Send Documents | iCare' }],
  [
    '/teacher/enrollment',
    {
      page: 'teacherEnrollment',
      role: 'teacher',
      navPage: 'enrollment',
      title: 'Enrollment | Teacher | iCare Daycare',
    },
  ],
  ['/privacy-notice', { page: 'privacyNotice', title: 'Privacy Notice | ICARE' }],
  [
    '/Dashboard',
    {
      page: 'studentDashboard',
      role: 'student',
      navPage: 'dashboard',
      title: 'Student Dashboard | iCare Daycare',
    },
  ],
  [
    '/admin_dashboard',
    {
      page: 'adminDashboard',
      role: 'admin',
      navPage: 'dashboard',
      title: 'Admin Dashboard | iCare',
    },
  ],
  [
    '/admin_activities',
    {
      page: 'adminActivities',
      role: 'admin',
      navPage: 'activities',
      title: 'Activity History | iCare',
    },
  ],
  [
    '/admin/profile',
    {
      page: 'adminProfile',
      role: 'admin',
      navPage: 'profile',
      title: 'My profile | Admin | iCare',
    },
  ],
  [
    '/admin_students',
    {
      page: 'adminStudents',
      role: 'admin',
      navPage: 'students',
      title: 'Students | Admin | iCare',
    },
  ],
  [
    '/admin/archived_students',
    {
      page: 'adminReadUnavailable',
      role: 'admin',
      navPage: 'students',
      view: 'archivedStudents',
      title: 'Page unavailable | Admin | iCare',
    },
  ],
  [
    '/admin_graduated_students',
    {
      page: 'adminReadUnavailable',
      role: 'admin',
      navPage: 'students',
      view: 'graduatedStudents',
      title: 'Page unavailable | Admin | iCare',
    },
  ],
  [
    '/add_teacher_admin',
    {
      page: 'adminReadUnavailable',
      role: 'admin',
      navPage: 'teachers',
      view: 'addTeacher',
      title: 'Page unavailable | Admin | iCare',
    },
  ],
  [
    '/admin_base',
    {
      page: 'adminReadUnavailable',
      role: 'admin',
      navPage: 'dashboard',
      view: 'adminHome',
      title: 'Page unavailable | Admin | iCare',
    },
  ],
  [
    '/admin_students_accounts',
    {
      page: 'adminReadUnavailable',
      role: 'admin',
      navPage: 'students',
      view: 'studentAccounts',
      title: 'Page unavailable | Admin | iCare',
    },
  ],
  [
    '/admin_enrollment',
    {
      page: 'adminEnrollment',
      role: 'admin',
      navPage: 'enrollment',
      title: 'Enrollment | Admin | iCare',
    },
  ],
  [
    '/admin/reports',
    {
      page: 'adminReadUnavailable',
      role: 'admin',
      navPage: 'reports',
      view: 'reports',
      title: 'Page unavailable | Admin | iCare',
    },
  ],
  [
    '/teacherdashboard',
    {
      page: 'teacherDashboard',
      role: 'teacher',
      navPage: 'dashboard',
      title: 'Teacher Dashboard | iCare Daycare',
    },
  ],
  [
    '/teacher/students',
    {
      page: 'teacherStudents',
      role: 'teacher',
      navPage: 'students',
      title: 'Assigned Students | iCare Daycare',
    },
  ],
  [
    '/teacher/attendance/calendar',
    {
      page: 'teacherAttendanceCalendar',
      role: 'teacher',
      navPage: 'attendance',
      title: 'Attendance Calendar | iCare Daycare',
    },
  ],
  [
    '/teacher/reports',
    {
      page: 'teacherUnavailable',
      role: 'teacher',
      navPage: 'reports',
      title: 'Page Unavailable | iCare Daycare',
      unavailableMessage:
        'Report history is unavailable in the approved data model.',
    },
  ],
  [
    '/teacher_Progress',
    {
      page: 'teacherUnavailable',
      role: 'teacher',
      navPage: 'progress',
      title: 'Page Unavailable | iCare Daycare',
      unavailableMessage:
        'Learning progress is unavailable because no learning-score data is modeled.',
    },
  ],
  [
    '/admin_teachers',
    {
      page: 'adminTeachers',
      role: 'admin',
      navPage: 'teachers',
      view: 'active',
      title: 'Teachers | Admin | iCare',
    },
  ],
  [
    '/admin/archived_teachers',
    {
      page: 'adminTeachers',
      role: 'admin',
      navPage: 'teachers',
      view: 'archived',
      title: 'Archived Teachers | Admin | iCare',
    },
  ],
  [
    '/super_admin/dashboard',
    { page: 'dashboard', title: 'Super Admin Dashboard | iCare' },
  ],
  [
    '/super_admin/activity-log',
    { page: 'activityLog', title: 'Activity log | Super Admin | iCare' },
  ],
  [
    '/super_admin/account',
    {
      page: 'superadminAccount',
      role: 'superadmin',
      navPage: 'account',
      title: 'Account | Super Admin | iCare',
    },
  ],
  [
    '/super_admin/settings',
    {
      page: 'superadminSettings',
      role: 'superadmin',
      navPage: 'settings',
      title: 'Settings | Super Admin | iCare',
    },
  ],
  [
    '/super_admin/messages',
    {
      page: 'superadminMessages',
      role: 'superadmin',
      navPage: 'messages',
      title: 'Messages | Super Admin | iCare',
    },
  ],
  [
    '/super_admin/admins',
    { page: 'admins', title: 'Admin Accounts | Super Admin | iCare' },
  ],
  [
    '/super_admin/admins/register',
    {
      page: 'admins',
      navPage: 'admins',
      registrationOpen: true,
      title: 'Admin Accounts | Super Admin | iCare',
    },
  ],
  [
    '/super_admin/teachers',
    {
      page: 'teachers',
      view: 'active',
      title: 'Teachers | Super Admin | iCare',
    },
  ],
  [
    '/superadmin/archived_teachers',
    {
      page: 'teachers',
      view: 'archived',
      title: 'Archived Teachers | Super Admin | iCare',
    },
  ],
  [
    '/super_admin/students',
    {
      page: 'students',
      view: 'active',
      title: 'Students | Super Admin | iCare',
    },
  ],
  [
    '/superadmin/students/archived',
    {
      page: 'students',
      view: 'archived',
      title: 'Archived Students | Super Admin | iCare',
    },
  ],
  [
    '/superadmin/archived_admins',
    {
      page: 'adminRecords',
      navPage: 'admins',
      view: 'archived',
      title: 'Archived Admins | Super Admin | iCare',
    },
  ],
  [
    '/super_admin/gamified',
    {
      page: 'gamified',
      title: 'Activity Records | Super Admin | iCare',
    },
  ],
  [
    '/super_admin/games-activities',
    {
      page: 'gamesActivities',
      role: 'superadmin',
      navPage: 'gamesActivities',
      title: 'Games & Activities | Super Admin | iCare',
    },
  ],
  [
    '/super_admin/announcements',
    {
      page: 'superadminAnnouncements',
      role: 'superadmin',
      navPage: 'announcements',
      title: 'Announcements | Super Admin | iCare',
    },
  ],
  [
    '/help-feedback',
    {
      page: 'helpFeedback',
      role: 'portalAudience',
      navPage: 'helpFeedback',
      title: 'Help & Feedback | iCare',
    },
  ],
  [
    '/announcements',
    {
      page: 'announcements',
      role: 'portalAudience',
      navPage: 'announcements',
      title: 'Announcements | iCare',
    },
  ],
])

const portalShellRoles = new Map([
  ['superadmin-portal', 'superadmin'],
  ['admin-portal', 'admin'],
  ['teacher-portal', 'teacher'],
  ['student-portal', 'student'],
])

export function getPortalShellRole(bodyClassName) {
  if (typeof bodyClassName !== 'string') return null
  const classes = new Set(bodyClassName.split(/\s+/).filter(Boolean))
  const matchingRoles = [...portalShellRoles]
    .filter(([bodyClass]) => classes.has(bodyClass))
    .map(([, role]) => role)
  return matchingRoles.length === 1 ? matchingRoles[0] : null
}

export function getApprovedPage(pathname) {
  const page = approvedPages.get(pathname)
  if (page) return page

  const adminStudentDetail = pathname.match(
    /^\/(?:view_admin_student|view_student)\/([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})$/,
  )
  if (adminStudentDetail) {
    return {
      page: 'adminStudentDetail',
      role: 'admin',
      navPage: 'students',
      studentId: adminStudentDetail[1],
      title: 'Student details | Admin | iCare',
    }
  }

  const teacherStudentDetail = pathname.match(
    /^\/teacher\/view_student\/([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})$/,
  )
  if (teacherStudentDetail) {
    return {
      page: 'teacherStudentDetail',
      role: 'teacher',
      navPage: 'students',
      studentId: teacherStudentDetail[1],
      title: 'Student Details | iCare Daycare',
    }
  }

  const teacherAttendanceDate = pathname.match(
    /^\/teacher\/attendance\/(\d{4}-\d{2}-\d{2})$/,
  )
  if (teacherAttendanceDate) {
    return {
      page: 'teacherAttendanceDate',
      role: 'teacher',
      navPage: 'attendance',
      selectedDate: teacherAttendanceDate[1],
      title: 'Attendance Record | iCare Daycare',
    }
  }

  const adminTeacherDetail = pathname.match(/^\/view_teacher\/(\d+)$/)
  if (adminTeacherDetail) {
    return {
      page: 'adminTeachers',
      role: 'admin',
      navPage: 'teachers',
      view: 'detail',
      teacherId: Number(adminTeacherDetail[1]),
      title: 'Teacher Profile | Admin | iCare',
    }
  }

  const adminEnrollmentDetail = pathname.match(
    /^\/admin\/view_enrollment\/(\d+)$/,
  )
  if (adminEnrollmentDetail) {
    return {
      page: 'adminReadUnavailable',
      role: 'admin',
      navPage: 'enrollment',
      view: 'enrollmentDetail',
      enrollmentId: Number(adminEnrollmentDetail[1]),
      title: 'Page unavailable | Admin | iCare',
    }
  }

  const teacherDetail = pathname.match(/^\/superadmin\/view_teacher\/(\d+)$/)
  if (teacherDetail) {
    return {
      page: 'teachers',
      view: 'detail',
      teacherId: Number(teacherDetail[1]),
      title: 'Teacher information | Super Admin | iCare',
    }
  }

  const liveTeacherDetail = pathname.match(
    /^\/superadmin\/view_teacher\/([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})$/,
  )
  if (liveTeacherDetail) {
    return {
      page: 'teachers',
      view: 'detail',
      teacherId: liveTeacherDetail[1],
      title: 'Teacher information | Super Admin | iCare',
    }
  }

  const adminDetail = pathname.match(/^\/superadmin\/view_admin\/(\d+)$/)
  if (adminDetail) {
    return {
      page: 'adminRecords',
      navPage: 'admins',
      view: 'detail',
      adminId: Number(adminDetail[1]),
      title: 'Admin information | Super Admin | iCare',
    }
  }

  const studentDetail = pathname.match(/^\/superadmin\/students\/(\d+)$/)
  if (!studentDetail) return null

  return {
    page: 'students',
    view: 'detail',
    studentId: Number(studentDetail[1]),
    title: 'Student information | Super Admin | iCare',
  }
}
