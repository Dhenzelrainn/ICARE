import assert from 'node:assert/strict'
import test from 'node:test'
import { ROLE_NAVIGATION } from './roleNavigation.js'

function summarizeLinks(role) {
  return role.navigationGroups.map(({ label, links }) => ({
    label,
    links: links.map(({
      label: linkLabel, href, page, comingSoon, showUnreadCount,
    }) => ({
      label: linkLabel,
      ...(href !== undefined ? { href } : {}),
      ...(page !== undefined ? { page } : {}),
      ...(comingSoon ? { comingSoon } : {}),
      ...(showUnreadCount ? { showUnreadCount } : {}),
    })),
  }))
}

test('Super Admin navigation uses the approved groups and existing destinations', () => {
  assert.deepEqual(summarizeLinks(ROLE_NAVIGATION.SuperAdmin), [
    {
      label: 'Overview',
      links: [
        {
          label: 'Dashboard',
          href: '/super_admin/dashboard',
          page: 'dashboard',
        },
      ],
    },
    {
      label: 'User Management',
      links: [
        { label: 'Admins', href: '/super_admin/admins', page: 'admins' },
        {
          label: 'Teachers',
          href: '/super_admin/teachers',
          page: 'teachers',
        },
        {
          label: 'Students',
          href: '/super_admin/students',
          page: 'students',
        },
      ],
    },
    {
        label: 'Learning & Games',
        links: [
          {
            label: 'Games & Activities',
            href: '/super_admin/games-activities',
            page: 'gamesActivities',
          },
        {
          label: 'Activity Records',
          href: '/super_admin/gamified',
          page: 'gamified',
        },
      ],
    },
    {
      label: 'Communication',
      links: [
        {
          label: 'Messages',
          href: '/super_admin/messages',
          page: 'messages',
        },
        {
          label: 'Announcements',
          href: '/super_admin/announcements',
          page: 'announcements',
          showUnreadCount: true,
        },
      ],
    },
    {
      label: 'Help & Support',
      links: [
        {
          label: 'Help & Feedback',
          href: '/help-feedback',
          page: 'helpFeedback',
        },
      ],
    },
    {
      label: 'System Management',
      links: [
        { label: 'Account', href: '/super_admin/account', page: 'account' },
        {
        label: 'Settings',
          href: '/super_admin/settings',
          page: 'settings',
        },
        {
          label: 'Activity log',
          href: '/super_admin/activity-log',
          page: 'activityLog',
        },
      ],
    },
  ])
  assert.equal(ROLE_NAVIGATION.SuperAdmin.brandHref, '/super_admin/dashboard')
  assert.equal(
    ROLE_NAVIGATION.SuperAdmin.brandImage.src,
    '/static/icare-logo3.png',
  )
})

test('Admin navigation keeps its existing destinations and adds announcements', () => {
  assert.deepEqual(summarizeLinks(ROLE_NAVIGATION.Admin), [
    {
      label: 'Overview',
      links: [
        { label: 'Dashboard', href: '/admin_dashboard', page: 'dashboard' },
      ],
    },
    {
      label: 'Records',
      links: [
        { label: 'Teachers', href: '/admin_teachers', page: 'teachers' },
        { label: 'Students', href: '/admin_students', page: 'students' },
        {
          label: 'Student Accounts',
          href: '/admin_students_accounts',
          page: 'studentAccounts',
        },
        {
          label: 'Activities',
          href: '/admin_activities',
          page: 'activities',
        },
        {
          label: 'Enrollment',
          href: '/admin_enrollment',
          page: 'enrollment',
        },
        { label: 'Reports', href: '/admin/reports', page: 'reports' },
      ],
    },
    {
      label: 'Communication',
      links: [
        {
          label: 'Announcements',
          href: '/announcements',
          page: 'announcements',
          showUnreadCount: true,
        },
        {
          label: 'Help & Feedback',
          href: '/help-feedback',
          page: 'helpFeedback',
        },
      ],
    },
  ])
  assert.equal(ROLE_NAVIGATION.Admin.bodyClass, 'admin-portal')
  assert.equal(ROLE_NAVIGATION.Admin.brandHref, '/admin_dashboard')
  assert.equal(
    ROLE_NAVIGATION.Admin.brandImage.src,
    '/static/icare_logo2.png',
  )
})

test('Teacher navigation keeps its existing destinations and adds announcements', () => {
  assert.deepEqual(summarizeLinks(ROLE_NAVIGATION.Teacher), [
    {
      label: 'Overview',
      links: [
        {
          label: 'Dashboard',
          href: '/teacherdashboard',
          page: 'dashboard',
        },
      ],
    },
    {
      label: 'Communication',
      links: [
        {
          label: 'Announcements',
          href: '/announcements',
          page: 'announcements',
          showUnreadCount: true,
        },
        {
          label: 'Help & Feedback',
          href: '/help-feedback',
          page: 'helpFeedback',
        },
      ],
    },
    {
      label: 'Teaching',
      links: [
        {
          label: 'Students Management',
          href: '/teacher/students',
          page: 'students',
        },
        {
          label: 'Reports',
          href: '/teacher/reports',
          page: 'reports',
        },
        {
          label: 'Attendance',
          href: '/teacher/attendance/calendar',
          page: 'attendance',
        },
        {
          label: 'Students Progress',
          href: '/teacher_Progress',
          page: 'progress',
        },
      ],
    },
  ])
  assert.equal(ROLE_NAVIGATION.Teacher.bodyClass, 'teacher-portal')
  assert.equal(ROLE_NAVIGATION.Teacher.brandHref, '/teacherdashboard')
  assert.equal(
    ROLE_NAVIGATION.Teacher.brandImage.src,
    '/static/icare_logo2.png',
  )
})

test('Student navigation adds announcements alongside the existing dashboard', () => {
  assert.deepEqual(summarizeLinks(ROLE_NAVIGATION.Student), [
    {
      label: 'Learning',
      links: [
        { label: 'Dashboard', href: '/Dashboard', page: 'dashboard' },
      ],
    },
    {
      label: 'Communication',
      links: [
        {
          label: 'Announcements',
          href: '/announcements',
          page: 'announcements',
          showUnreadCount: true,
        },
        {
          label: 'Help & Feedback',
          href: '/help-feedback',
          page: 'helpFeedback',
        },
      ],
    },
  ])
  assert.equal(ROLE_NAVIGATION.Student.bodyClass, 'student-portal')
  assert.equal(ROLE_NAVIGATION.Student.brandHref, '/Dashboard')
  assert.equal(
    ROLE_NAVIGATION.Student.brandImage.src,
    '/static/icare_logo2.png',
  )
})

test('all role shells retain the POST logout endpoint', () => {
  for (const role of Object.values(ROLE_NAVIGATION)) {
    assert.deepEqual(
      {
        label: role.logout.label,
        action: role.logout.action,
        method: role.logout.method,
      },
      {
        label: 'Logout',
        action: '/logout',
        method: 'post',
      },
    )
  }
})
