import {
  Brain,
  ChartColumn,
  ClipboardList,
  CircleUserRound,
  FolderCheck,
  Gamepad2,
  GraduationCap,
  LayoutGrid,
  LifeBuoy,
  Megaphone,
  MessagesSquare,
  NotebookText,
  Settings,
  UserRoundCog,
  UsersRound,
} from 'lucide-react'

const logout = {
  label: 'Logout',
  action: '/logout',
  method: 'post',
}

export const ROLE_NAVIGATION = {
  SuperAdmin: {
    bodyClass: 'superadmin-portal',
    sidebarLabel: 'Super Admin sidebar',
    navigationLabel: 'Super Admin navigation',
    brandHref: '/super_admin/dashboard',
    brandImage: {
      src: '/static/icare-logo3.png',
      width: 218,
      height: 73,
      alt: 'iCare Daycare Management System',
    },
    logout,
    navigationGroups: [
      {
        label: 'Overview',
        links: [
          {
            label: 'Dashboard',
            href: '/super_admin/dashboard',
            page: 'dashboard',
            Icon: LayoutGrid,
          },
        ],
      },
      {
        label: 'User Management',
        links: [
          {
            label: 'Admins',
            href: '/super_admin/admins',
            page: 'admins',
            Icon: UserRoundCog,
          },
          {
            label: 'Teachers',
            href: '/super_admin/teachers',
            page: 'teachers',
            Icon: GraduationCap,
          },
          {
            label: 'Students',
            href: '/super_admin/students',
            page: 'students',
            Icon: Brain,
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
            Icon: Gamepad2,
          },
          {
            label: 'Activity Records',
            href: '/super_admin/gamified',
            page: 'gamified',
            Icon: ChartColumn,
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
            Icon: MessagesSquare,
          },
          {
            label: 'Announcements',
            href: '/super_admin/announcements',
            page: 'announcements',
            showUnreadCount: true,
            Icon: Megaphone,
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
            Icon: LifeBuoy,
          },
        ],
      },
      {
        label: 'System Management',
        links: [
          {
            label: 'Account',
            href: '/super_admin/account',
            page: 'account',
            Icon: CircleUserRound,
          },
          {
            label: 'Settings',
            href: '/super_admin/settings',
            page: 'settings',
            Icon: Settings,
          },
          {
            label: 'Activity log',
            href: '/super_admin/activity-log',
            page: 'activityLog',
            Icon: NotebookText,
          },
        ],
      },
    ],
  },
  Admin: {
    bodyClass: 'admin-portal',
    sidebarLabel: 'Admin sidebar',
    navigationLabel: 'Admin navigation',
    brandHref: '/admin_dashboard',
    brandImage: {
      src: '/static/icare_logo2.png',
      width: 218,
      height: 73,
      alt: 'iCare Daycare Management System',
    },
    logout,
    navigationGroups: [
      {
        label: 'Overview',
        links: [
          {
            label: 'Dashboard',
            href: '/admin_dashboard',
            page: 'dashboard',
            Icon: LayoutGrid,
          },
          {
            label: 'Activity History',
            href: '/admin_activities',
            page: 'activities',
            Icon: NotebookText,
          },
        ],
      },
      {
        label: 'Records',
        links: [
          {
            label: 'Teachers',
            href: '/admin_teachers',
            page: 'teachers',
            Icon: UsersRound,
          },
          {
            label: 'Students',
            href: '/admin_students',
            page: 'students',
            Icon: GraduationCap,
          },
          {
            label: 'Enrollment',
            href: '/admin_enrollment',
            page: 'enrollment',
            Icon: FolderCheck,
          },
        ],
      },
      {
        label: 'Reporting',
        links: [
          {
            label: 'Reports',
            href: '/admin/reports',
            page: 'reports',
            Icon: ChartColumn,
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
            Icon: Megaphone,
          },
        ],
      },
      {
        label: 'Support',
        links: [
          {
            label: 'Help & Feedback',
            href: '/help-feedback',
            page: 'helpFeedback',
            Icon: LifeBuoy,
          },
        ],
      },
    ],
  },
  Teacher: {
    bodyClass: 'teacher-portal',
    sidebarLabel: 'Teacher sidebar',
    navigationLabel: 'Teacher navigation',
    brandHref: '/teacherdashboard',
    brandImage: {
      src: '/static/icare_logo2.png',
      width: 218,
      height: 73,
      alt: 'iCare Daycare Management System',
    },
    logout,
    navigationGroups: [
      {
        label: 'Overview',
        links: [
          {
            label: 'Dashboard',
            href: '/teacherdashboard',
            page: 'dashboard',
            Icon: LayoutGrid,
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
            Icon: Megaphone,
          },
          {
            label: 'Help & Feedback',
            href: '/help-feedback',
            page: 'helpFeedback',
            Icon: LifeBuoy,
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
            Icon: UsersRound,
          },
          {
            label: 'Enrollment',
            href: '/teacher/enrollment',
            page: 'enrollment',
            Icon: ClipboardList,
          },
          {
            label: 'Reports',
            href: '/teacher/reports',
            page: 'reports',
            Icon: NotebookText,
          },
          {
            label: 'Attendance',
            href: '/teacher/attendance/calendar',
            page: 'attendance',
            Icon: FolderCheck,
          },
          {
            label: 'Students Progress',
            href: '/teacher_Progress',
            page: 'progress',
            Icon: ChartColumn,
          },
        ],
      },
    ],
  },
  Student: {
    bodyClass: 'student-portal',
    sidebarLabel: 'Student sidebar',
    navigationLabel: 'Student navigation',
    brandHref: '/Dashboard',
    brandImage: {
      src: '/static/icare_logo2.png',
      width: 218,
      height: 73,
      alt: 'iCare Daycare Management System',
    },
    logout,
    navigationGroups: [
      {
        label: 'Learning',
        links: [
          {
            label: 'Dashboard',
            href: '/Dashboard',
            page: 'dashboard',
            Icon: LayoutGrid,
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
            Icon: Megaphone,
          },
          {
            label: 'Help & Feedback',
            href: '/help-feedback',
            page: 'helpFeedback',
            Icon: LifeBuoy,
          },
        ],
      },
    ],
  },
}
