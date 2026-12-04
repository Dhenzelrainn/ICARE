import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import test from 'node:test'

const [
  styles,
  tokens,
  shellStyles,
  adminAccountsStyles,
  adminTeachersStyles,
  registrationStyles,
  paginationComponent,
  studentsPage,
  studentsTable,
  teachersPage,
  adminsPage,
  adminRecordsPage,
  gamifiedPage,
  adminDashboard,
  badgeComponent,
  adminRegistration,
  adminTeachersPage,
  tableComponent,
] =
  await Promise.all([
    readFile(new URL('./App.css', import.meta.url), 'utf8'),
    readFile(new URL('../../static/css/app.css', import.meta.url), 'utf8'),
    readFile(new URL('../../static/css/superadmin.css', import.meta.url), 'utf8'),
    readFile(
      new URL('../../static/css/superadmin-admins.css', import.meta.url),
      'utf8',
    ),
    readFile(new URL('./pages/admin/teachers/AdminTeachers.css', import.meta.url), 'utf8'),
    readFile(
      new URL('../../static/css/superadmin-register-admin.css', import.meta.url),
      'utf8',
    ),
    readFile(new URL('./components/ui/pagination.jsx', import.meta.url), 'utf8'),
    readFile(new URL('./pages/superadmin/records/SuperAdminStudents.jsx', import.meta.url), 'utf8'),
    readFile(
      new URL('./components/superadmin/records/SuperAdminStudentRecords.jsx', import.meta.url),
      'utf8',
    ),
    readFile(new URL('./pages/superadmin/records/SuperAdminTeachers.jsx', import.meta.url), 'utf8'),
    readFile(new URL('./pages/superadmin/accounts/AdminAccounts.jsx', import.meta.url), 'utf8'),
    readFile(
      new URL('./pages/superadmin/records/SuperAdminAdminRecords.jsx', import.meta.url),
      'utf8',
    ),
    readFile(
      new URL('./pages/superadmin/games/SuperAdminGamified.jsx', import.meta.url),
      'utf8',
    ),
    readFile(
      new URL('./pages/admin/dashboard/AdminDashboard.jsx', import.meta.url),
      'utf8',
    ),
    readFile(new URL('./components/ui/badge.jsx', import.meta.url), 'utf8'),
    readFile(new URL('./pages/superadmin/accounts/AdminRegistration.jsx', import.meta.url), 'utf8'),
    readFile(new URL('./pages/admin/teachers/AdminTeachers.jsx', import.meta.url), 'utf8'),
    readFile(new URL('./components/ui/table.jsx', import.meta.url), 'utf8'),
  ])

test('React roles share the Super Admin shell styling without changing page scope', () => {
  assert.match(
    shellStyles,
    /body:is\(\.role-shell,\s*\.superadmin-portal\)\s*\{/,
  )
  assert.match(
    shellStyles,
    /:is\(\.role-shell,\s*\.superadmin-portal\)\s+\.sidebar\s*\{/,
  )
  assert.match(
    shellStyles,
    /:is\(\.role-shell,\s*\.superadmin-portal\)\s+\.sidebar-nav :is\(\.nav-link,\s*\.role-sidebar-link\)\s*\{/,
  )
  assert.match(
    shellStyles,
    /sidebar-nav \.role-sidebar-link\[data-active\]/,
  )
  assert.match(
    shellStyles,
    /sidebar-nav :is\(\.nav,\s*\.role-sidebar-menu\)\s*\{[^}]*gap:\s*var\(--space-1\);/,
  )
  assert.match(
    styles,
    /body\.role-shell \.role-sidebar \.sidebar-nav \.role-sidebar-link svg/,
  )
  assert.match(
    tokens,
    /:focus-visible\s*\{\s*outline:\s*3px solid var\(--color-focus\);\s*outline-offset:\s*3px;/,
  )
  assert.match(
    styles,
    /:is\(\.role-shell,\s*\.superadmin-portal\)\s+\.sidebar-backdrop:focus-visible/,
  )
  assert.match(shellStyles, /\.superadmin-portal \.superadmin-page\s*\{/)
})

test('shared role sidebar sections use a tighter inter-group gap', () => {
  assert.match(
    styles,
    /:is\(\.role-shell,\s*\.superadmin-portal\)\s+\.sidebar-nav > div \+ div\s*\{\s*margin-top:\s*var\(--space-2\);\s*\}/,
  )
})

test('React role sidebar hover is a solid navy fill with white text and icons', () => {
  assert.match(
    styles,
    /body\.role-shell \.role-sidebar \.sidebar-nav \.role-sidebar-link:hover:not\(\[data-active\]\):not\(\[aria-current="page"\]\):not\(:disabled\),[\s\S]*?\.sidebar-footer \.role-sidebar-link:hover:not\(\[data-active\]\):not\(\[aria-current="page"\]\)\s*\{\s*background:\s*var\(--color-primary\);\s*color:\s*var\(--color-canvas\);/,
  )
  assert.match(
    styles,
    /\.sidebar-footer \.role-sidebar-link:hover:not\(\[data-active\]\):not\(\[aria-current="page"\]\) svg\s*\{\s*color:\s*var\(--color-canvas\);/,
  )
})

test('shared sidebar hover uses the documented surface without replacing the active state', () => {
  assert.match(
    shellStyles,
    /:is\(\.role-shell,\s*\.superadmin-portal\) \.sidebar-nav :is\(\.nav-link,\s*\.role-sidebar-link\):hover,[\s\S]*?:is\(\.role-shell,\s*\.superadmin-portal\) \.sidebar-footer :is\(\.nav-link,\s*\.role-sidebar-link\):hover\s*\{[^}]*background:\s*var\(--color-surface-hover\);[^}]*color:\s*var\(--color-primary\);/,
  )
  assert.match(
    shellStyles,
    /:is\(\.role-shell,\s*\.superadmin-portal\) \.sidebar-nav :is\(\.nav-link,\s*\.role-sidebar-link\):hover:not\(\.active\):not\(\[aria-current="page"\]\):not\(\[data-active\]\) i,[\s\S]*?:is\(\.role-shell,\s*\.superadmin-portal\) \.sidebar-footer :is\(\.nav-link,\s*\.role-sidebar-link\):hover:not\(\.active\):not\(\[aria-current="page"\]\):not\(\[data-active\]\) i\s*\{[^}]*color:\s*var\(--color-primary\);/,
  )
  assert.match(
    shellStyles,
    /sidebar-nav \.role-sidebar-link\[data-active\][\s\S]*?background:\s*#eff6ff;[\s\S]*?box-shadow:\s*inset 3px 0 0 #3a82fc;/,
  )
})

test('shadcn sidebar styling keeps ICARE surfaces, widths, and mobile overlay', () => {
  assert.match(
    styles,
    /body\.role-shell \.role-sidebar \[data-slot="sidebar-inner"\]\s*\{[^}]*padding:\s*var\(--space-4\) var\(--space-3\);[^}]*background:\s*var\(--color-canvas\);/,
  )
  assert.match(
    styles,
    /body\.role-shell \[data-slot="sidebar"\]\[data-state="collapsed"\] \.role-sidebar \.role-sidebar-link__label\s*\{[^}]*clip:\s*rect\(0,\s*0,\s*0,\s*0\);/,
  )
  assert.match(
    styles,
    /body\.role-shell \[data-slot="sheet-overlay"\]\s*\{[^}]*background:\s*rgb\(23 50 77 \/ 38%\);[^}]*backdrop-filter:\s*none;/,
  )
  assert.match(
    styles,
    /body\.role-shell \.role-sidebar\[data-slot="sidebar"\]\[data-mobile="true"\]\s*\{[^}]*width:\s*min\(250px,\s*calc\(100vw - 24px\)\);/,
  )
  assert.match(
    styles,
    /@media \(prefers-reduced-motion: reduce\) \{[^}]*body\.role-shell \[data-slot="sheet-overlay"\][^}]*body\.role-shell \.role-sidebar\[data-slot="sidebar"\]\[data-mobile="true"\][^}]*transition:\s*none;/,
  )
  assert.match(
    styles,
    /body\.role-shell \.main\s*\{[^}]*min-width:\s*0;[^}]*margin-left:\s*0;/,
  )
})

test('collapsed sidebar toggle centers with nav icons without a button box', () => {
  assert.match(
    styles,
    /body\.role-shell \[data-slot="sidebar"\]\[data-state="collapsed"\] \.role-sidebar \.sidebar-header\s*\{[^}]*display:\s*flex;[^}]*min-height:\s*44px;[^}]*align-items:\s*center;[^}]*justify-content:\s*center;[^}]*flex-direction:\s*row;/,
  )
  assert.match(
    styles,
    /body\.role-shell \[data-slot="sidebar"\]\[data-state="collapsed"\] \.role-sidebar \.role-sidebar-group\s*\{[^}]*padding:\s*0 !important;/,
  )
  assert.match(
    styles,
    /body\.role-shell \[data-slot="sidebar"\]\[data-state="collapsed"\] \.role-sidebar \.role-sidebar-menu > \[data-slot="sidebar-menu-item"\]\s*\{[^}]*display:\s*flex;[^}]*justify-content:\s*center;/,
  )
  assert.match(
    styles,
    /body\.role-shell \[data-slot="sidebar"\]\[data-state="collapsed"\] \.role-sidebar \.toggle-btn\s*\{[^}]*width:\s*44px;[^}]*height:\s*44px;[^}]*align-self:\s*center;[^}]*margin-inline:\s*auto;/,
  )
  assert.match(
    styles,
    /body\.role-shell \.role-sidebar \.toggle-btn:hover\s*\{[^}]*border:\s*0 !important;[^}]*background:\s*transparent !important;/,
  )
})

test('React page loading states use shared role shell spacing', () => {
  assert.match(
    styles,
    /:is\(\.role-shell,\s*\.superadmin-portal\)\s+\.role-page-loading\s*\{[^}]*min-height:\s*12rem;[^}]*place-items:\s*center;/,
  )
})

test('Admin profile account sits at the heading edge and reflows without clipping', () => {
  assert.match(adminDashboard, /className="[^"]*admin-dashboard-heading"/)
  assert.match(
    styles,
    /\.role-shell \.admin-dashboard-heading\s*\{[^}]*display:\s*flex;[^}]*justify-content:\s*space-between;[^}]*flex-wrap:\s*wrap;/,
  )
  assert.match(
    styles,
    /\.role-shell \.admin-dashboard-account\s*\{[^}]*min-height:\s*44px;/,
  )
})

test('record search field fills the mobile toolbar without stretching its clear icon', () => {
  const toolbarStart = styles.indexOf('.superadmin-records-toolbar__controls')
  const mobileStyles = styles.slice(
    styles.indexOf('@media (max-width: 520px)', toolbarStart),
  )

  assert.match(
    mobileStyles,
    /\.superadmin-portal \.superadmin-records-toolbar__field,\s*\.superadmin-portal \.superadmin-records-toolbar__field--search,\s*\.superadmin-portal \.superadmin-records-toolbar__field--year\s*\{[^}]*width:\s*100%;[^}]*flex:\s*0 0 auto;/,
  )
})

test('student tables scroll inside a named region with a visible focus outline', () => {
  assert.match(
    styles,
    /\.superadmin-portal \.superadmin-students-table-region\s*\{[^}]*overflow-x:\s*auto;[^}]*overflow-y:\s*hidden;/,
  )
  assert.match(
    styles,
    /\.superadmin-portal \.superadmin-students-table-region:focus-visible\s*\{[^}]*outline:\s*3px solid var\(--color-focus\);/,
  )
})

test('student filters stack on narrow screens and keep controls at least 44px high', () => {
  const recordsMobileStyles = styles.slice(
    styles.indexOf(
      '@media (max-width: 520px)',
      styles.indexOf('.superadmin-portal .superadmin-records-results'),
    ),
  )
  assert.match(
    recordsMobileStyles,
    /\.superadmin-portal \.superadmin-records-toolbar__controls--filters\s*\{[^}]*flex-direction:\s*column;/,
  )
  assert.match(
    recordsMobileStyles,
    /\.superadmin-portal \.superadmin-records-toolbar__field--year\s*\{[^}]*width:\s*100%;[^}]*flex:\s*0 0 auto;/,
  )
  assert.match(
    styles,
    /\.superadmin-portal \.superadmin-records-header-link\s*\{[^}]*min-height:\s*44px;/,
  )
})

test('student and teacher navigation links use the filled button variant', () => {
  for (const page of [studentsPage, teachersPage]) {
    assert.equal(
      page.match(/variant:\s*'default',\s*className:\s*'superadmin-records-header-link'/g)?.length,
      2,
    )
  }
})

test('the year filter uses a single thin visible focus outline', () => {
  assert.match(
    styles,
    /\.superadmin-portal \.superadmin-records-year-select select:focus-visible\s*\{[^}]*box-shadow:\s*none;[^}]*outline:\s*1px solid var\(--color-muted\);/,
  )
})

test('teacher and student results use the shared Admin Accounts surface and table treatment', () => {
  assert.match(
    styles,
    /\.superadmin-portal \.superadmin-teachers-table-region\s*\{[^}]*border:\s*0;[^}]*background:\s*transparent;/,
  )
  assert.match(
    styles,
    /\.superadmin-portal \.superadmin-students-table-region\s*\{[^}]*border:\s*0;[^}]*background:\s*transparent;/,
  )
  assert.match(
    styles,
    /\.superadmin-portal \.superadmin-records-results\s*\{[^}]*min-width:\s*0;/,
  )
})

test('User Management tables align their headers and data with consistent spacing', () => {
  assert.match(tableComponent, /textAlign = ['"]center['"]/)
  assert.match(tableComponent, /density = ['"]default['"]/)
  assert.match(teachersPage, /<Table\s+textAlign="left"/)
  assert.match(studentsTable, /<Table\s+textAlign="left"/)
  assert.match(teachersPage, /textAlign=\{column === 'Details' \? 'right' : 'left'\}[\s\S]*?density="compact"/)
  assert.match(studentsTable, /textAlign="left" density="compact"/)
  assert.match(teachersPage, /textAlign="right" density="compact"/)
  assert.match(studentsTable, /textAlign="right" density="compact"/)
  assert.match(
    styles,
    /\.superadmin-portal :is\(\s*\.admin-accounts-table,\s*\.superadmin-teachers-table,\s*\.superadmin-students-table,\s*\.superadmin-admin-records-table\s*\)[\s\S]*?\{[^}]*padding:\s*var\(--space-2\)\s+var\(--space-4\);[^}]*text-align:\s*left;/,
  )
  assert.match(adminRecordsPage, /className="table align-middle superadmin-admin-records-table"/)
  assert.match(adminAccountsStyles, /\.admin-accounts-table > thead th\s*\{[^}]*text-align:\s*left;/)
  assert.match(adminAccountsStyles, /\.admin-accounts-table > tbody > tr > td\s*\{[^}]*text-align:\s*left;/)
  assert.match(adminAccountsStyles, /padding:\s*var\(--space-2\)\s+var\(--space-4\);/)
})

test('teacher information separates its summary and reflows the detail groups', () => {
  assert.match(
    teachersPage,
    /<article[\s\S]*?className="superadmin-teachers-profile"[\s\S]*?aria-labelledby="teacher-profile-name"/,
  )
  assert.match(
    teachersPage,
    /className="superadmin-teachers-profile__summary"/,
  )
  assert.match(
    styles,
    /\.superadmin-portal \.superadmin-teachers-profile\s*\{[^}]*display:\s*grid;[^}]*margin-inline:\s*auto;[^}]*gap:\s*var\(--space-4\);/,
  )
  assert.match(
    styles,
    /\.superadmin-portal \.superadmin-teachers-profile \[data-slot="card"\]\s*\{[^}]*border:\s*1px solid var\(--color-border\);[^}]*background:\s*var\(--color-canvas\);[^}]*box-shadow:\s*none;/,
  )
  assert.match(
    styles,
    /\.superadmin-portal \.superadmin-teachers-profile__group dl\s*\{[^}]*grid-template-columns:\s*repeat\(3,\s*minmax\(0,\s*1fr\)\);/,
  )
  assert.match(
    styles,
    /@media \(min-width: 521px\) and \(max-width: 800px\) \{[\s\S]*?\.superadmin-portal \.superadmin-teachers-profile__group dl\s*\{[^}]*grid-template-columns:\s*repeat\(2,\s*minmax\(0,\s*1fr\)\);/,
  )
  assert.match(
    styles,
    /@media \(max-width: 520px\) \{[\s\S]*?\.superadmin-portal \.superadmin-teachers-profile__group dl\s*\{[^}]*grid-template-columns:\s*minmax\(0,\s*1fr\);/,
  )
  assert.match(
    styles,
    /@media \(min-width: 801px\) and \(max-width: 960px\) \{[\s\S]*?\.superadmin-portal \.superadmin-teachers-profile__details-grid\s*\{[^}]*grid-template-columns:\s*minmax\(0,\s*1fr\);/,
  )
  assert.match(
    styles,
    /@media \(min-width: 521px\) and \(max-width: 1279px\) \{[\s\S]*?\.superadmin-portal \.superadmin-teachers-profile__group--contact dl\s*\{[^}]*grid-template-columns:\s*repeat\(2,\s*minmax\(0,\s*1fr\)\);/,
  )
})

test('Super Admin detail and record navigation links are solid blue without underlines', () => {
  assert.match(
    studentsTable,
    /buttonVariants\(\{\s*variant:\s*'default',\s*size:\s*'sm',\s*className:\s*'superadmin-students-details-link min-h-11'/,
  )
  assert.match(
    teachersPage,
    /buttonVariants\(\{\s*variant:\s*'default',\s*size:\s*'sm',[\s\S]*?superadmin-teachers-details-link min-h-11/,
  )
  assert.match(
    adminRecordsPage,
    /buttonVariants\(\{\s*variant:\s*'default',\s*size:\s*'sm',\s*className:\s*'superadmin-admin-records-details-link min-h-11'/,
  )
  assert.match(
    styles,
    /\.superadmin-portal \.superadmin-teachers-details-link,\s*\.superadmin-portal \.superadmin-students-details-link,\s*\.superadmin-portal \.superadmin-admin-records-details-link,\s*\.superadmin-portal \.superadmin-records-header-link\s*\{[^}]*border-color:\s*var\(--color-primary\)\s*!important;[^}]*background-color:\s*var\(--color-primary\)\s*!important;[^}]*color:\s*var\(--color-canvas\)\s*!important;[^}]*text-decoration:\s*none\s*!important;/,
  )
  assert.match(
    styles,
    /\.superadmin-portal \.superadmin-teachers-details-link:hover:not\(:disabled\),\s*\.superadmin-portal \.superadmin-students-details-link:hover:not\(:disabled\),\s*\.superadmin-portal \.superadmin-admin-records-details-link:hover:not\(:disabled\),[\s\S]*?\{[^}]*background-color:\s*var\(--color-primary-hover\)\s*!important;/,
  )
})

test('student profile centers its cards while keeping field text left aligned', () => {
  assert.match(
    styles,
    /\.superadmin-portal \.superadmin-students-profile\s*\{[^}]*margin-inline:\s*auto;/,
  )
  assert.match(
    styles,
    /\.superadmin-portal \.superadmin-students-profile__facts > div,\s*\.superadmin-portal \.superadmin-students-profile__group dl > div\s*\{[^}]*text-align:\s*left;/,
  )
})

test('record search clear actions have no box and retain a visible keyboard focus', () => {
  assert.match(
    styles,
    /\.superadmin-portal \.superadmin-record-search-clear\s*\{[^}]*min-width:\s*44px;[^}]*min-height:\s*44px;[^}]*border:\s*0\s*!important;[^}]*background-color:\s*transparent\s*!important;/,
  )
  assert.match(
    styles,
    /\.superadmin-portal \.superadmin-record-search-clear:focus-visible\s*\{[^}]*outline:\s*3px solid var\(--color-focus\);/,
  )
})

test('Students uses the shared Super Admin page heading styles', () => {
  assert.match(
    studentsPage,
    /<header className="page-header superadmin-students-header">/,
  )
})

test('Super Admin notices use the documented semantic surface colors', () => {
  assert.match(tokens, /--color-info-surface:\s*#eff6ff;/i)
  assert.match(tokens, /--color-success-surface:\s*#f0fdf4;/i)
  assert.match(tokens, /--color-warning-surface:\s*#fffbeb;/i)
  assert.match(tokens, /--color-error-surface:\s*#fef2f2;/i)

  for (const [className, token] of [
    ['alert-info', 'info'],
    ['alert-success', 'success'],
    ['alert-warning', 'warning'],
    ['alert-danger', 'error'],
  ]) {
    assert.match(
      styles,
      new RegExp(
        `\\.superadmin-portal \\.${className}\\s*\\{[^}]*background-color:\\s*var\\(--color-${token}-surface\\);`,
      ),
    )
  }
})

test('Admin, Teacher, and Student statuses use outlined semantic badges', () => {
  for (const page of [adminsPage, teachersPage, studentsTable]) {
    assert.match(page, /superadmin-status--success/)
    assert.match(page, /superadmin-status--neutral/)
  }
  assert.match(adminsPage, /from ['"]@\/components\/ui\/badge['"]/)
  assert.match(adminsPage, /<Badge[\s\S]*?className=\{`superadmin-status/)

  const superAdminBadgeRule = styles.match(
    /\.superadmin-portal \.superadmin-status\s*\{([^}]+)\}/,
  )?.[1]
  assert.ok(superAdminBadgeRule)
  assert.match(superAdminBadgeRule, /border:\s*1px solid var\(--color-muted\);/)
  assert.match(
    superAdminBadgeRule,
    /border-color:\s*var\(--color-muted\)\s*!important;/,
  )
  assert.match(superAdminBadgeRule, /border-radius:\s*9999px;/)

  for (const [variant, borderToken, surfaceToken, textToken] of [
    ['success', 'success', 'success-surface', 'success'],
    ['warning', 'warning', 'warning-surface', 'warning'],
    ['danger', 'danger', 'error-surface', 'danger'],
    ['info', 'info', 'info-surface', 'info'],
    ['neutral', 'muted', 'surface', 'muted'],
  ]) {
    assert.match(
      styles,
      new RegExp(
        `\\.superadmin-portal \\.superadmin-status--${variant}\\s*\\{[^}]*border-color:\\s*var\\(--color-${borderToken}\\)\\s*!important;[^}]*background-color:\\s*var\\(--color-${surfaceToken}\\);[^}]*color:\\s*var\\(--color-${textToken}\\);`,
      ),
    )
  }

  assert.match(
    tokens,
    /\.badge\.bg-success,\s*\.badge\.badge-active\s*\{[^}]*background-color:\s*var\(--color-success-surface\)\s*!important;[^}]*color:\s*var\(--color-success\)\s*!important;/,
  )
  assert.match(
    tokens,
    /\.badge\.bg-warning[\s\S]*?background-color:\s*var\(--color-warning-surface\)\s*!important;[\s\S]*?color:\s*var\(--color-warning\)\s*!important;/,
  )
  assert.match(
    tokens,
    /\.badge\.bg-danger[\s\S]*?background-color:\s*var\(--color-error-surface\)\s*!important;[\s\S]*?color:\s*var\(--color-danger\)\s*!important;/,
  )
  assert.match(
    tokens,
    /\.badge\.bg-secondary,\s*\.badge\.bg-dark,\s*\.badge\.badge-graduated\s*\{[^}]*background-color:\s*var\(--color-surface\)\s*!important;[^}]*color:\s*var\(--color-muted\)\s*!important;/,
  )
})

test('Admin teacher and registration progress badges share the outlined treatment', () => {
  assert.match(adminTeachersPage, /from ['"]\.\.\/\.\.\/\.\.\/components\/ui\/badge\.jsx['"]/)
  assert.match(adminTeachersPage, /<Badge[\s\S]*?className=\{`admin-teachers-status/)
  assert.match(adminRegistration, /from ['"]\.\.\/\.\.\/\.\.\/components\/ui\/badge\.jsx['"]/)
  assert.match(adminRegistration, /<Badge[\s\S]*?className="registration-summary__status"/)

  assert.match(
    adminTeachersStyles,
    /\.role-shell \.admin-teachers-status\s*\{[^}]*justify-content:\s*center;[^}]*text-align:\s*center;/,
  )
  assert.match(
    adminTeachersStyles,
    /\.role-shell \.admin-teachers-status\s*\{[^}]*line-height:\s*1\.25;/,
  )
  assert.match(
    adminTeachersStyles,
    /\.role-shell \.admin-teachers-status\s*\{[^}]*border-radius:\s*9999px;[^}]*background:\s*var\(--color-surface\);[^}]*color:\s*var\(--color-muted\);/,
  )
  assert.match(
    adminTeachersStyles,
    /\.role-shell \.admin-teachers-status--active\s*\{[^}]*border-color:\s*var\(--color-success\);[^}]*background:\s*var\(--color-success-surface\);[^}]*color:\s*var\(--color-success\);/,
  )
  assert.match(
    styles,
    /\.role-shell \.registration-summary__status\s*\{[^}]*border-radius:\s*9999px;[^}]*background-color:\s*var\(--color-surface\);/,
  )
  assert.match(
    styles,
    /\.role-shell \.registration-summary__steps li\.is-complete \.registration-summary__status\s*\{[^}]*background-color:\s*var\(--color-success-surface\);[^}]*color:\s*var\(--color-success\);/,
  )
  assert.match(
    registrationStyles,
    /\.superadmin-portal \.registration-summary__status\s*\{[^}]*justify-content:\s*center;[^}]*text-align:\s*center;/,
  )
  assert.match(
    registrationStyles,
    /\.superadmin-portal \.registration-summary__status\s*\{[^}]*line-height:\s*1\.25;/,
  )
  assert.match(
    registrationStyles,
    /\.superadmin-portal \.registration-summary__status\s*\{[^}]*border-radius:\s*9999px;[^}]*background:\s*var\(--color-surface\);/,
  )
})

test('shared shadcn badges use centered, content-sized status labels', () => {
  assert.match(
    badgeComponent,
    /inline-flex h-auto min-h-6 w-fit shrink-0 items-center justify-center gap-1/,
  )
  assert.match(
    badgeComponent,
    /px-2 py-0\.5 text-xs text-center font-medium leading-4 whitespace-nowrap/,
  )
  assert.doesNotMatch(badgeComponent, /\bh-5\b/)

  for (const [source, selector] of [
    [styles, /\.superadmin-portal \.superadmin-status\s*\{([^}]+)\}/],
    [styles, /\.role-shell \.registration-summary__status\s*\{([^}]+)\}/],
    [adminTeachersStyles, /\.role-shell \.admin-teachers-status\s*\{([^}]+)\}/],
    [tokens, /\.status-tag\s*\{([^}]+)\}/],
  ]) {
    const rule = source.match(selector)?.[1]
    assert.ok(rule)
    assert.match(rule, /justify-content:\s*center;/)
    assert.match(rule, /text-align:\s*center;/)
    assert.match(rule, /line-height:\s*1\.25;/)
  }

  assert.match(
    tokens,
    /\.badge\.bg-success,[\s\S]*?display:\s*inline-flex;[^}]*align-items:\s*center;[^}]*justify-content:\s*center;[^}]*text-align:\s*center;[^}]*line-height:\s*1\.25;/,
  )
})

test('Admin Accounts content aligns to the Super Admin shell gutter', () => {
  assert.match(
    adminAccountsStyles,
    /\.superadmin-portal \.admin-accounts-page\s*\{[^}]*max-width:\s*none;[^}]*margin-inline:\s*0;/,
  )
})

test('embedded admin registration reads as a section inside Admin Accounts', () => {
  assert.match(
    adminsPage,
    /<AdminRegistration embedded onCancel=\{closeRegistration\} \/>/,
  )
  assert.match(
    registrationStyles,
    /\.admin-registration-page--embedded\s*\{[^}]*margin-top:\s*var\(--space-6\);[^}]*padding-top:\s*var\(--space-6\);[^}]*border-top:\s*1px solid var\(--color-border\);/,
  )
  assert.match(
    registrationStyles,
    /\.admin-registration-page--embedded \.admin-registration-header h2\s*\{[^}]*font-size:\s*var\(--font-size-lg\);[^}]*font-weight:\s*750;/,
  )
})

test('Admin Accounts uses shared shadcn pagination controls', () => {
  assert.match(
    adminsPage,
    /from ['"]@\/components\/ui\/pagination['"]/,
  )
  assert.match(
    adminsPage,
    /<Pagination\b[^>]*aria-label="Admin account pages"/,
  )
  assert.match(
    adminsPage,
    /isDisabled={!pageResult\.hasPrevious}[\s\S]*?handlePaginationClick\([\s\S]*?pageResult\.page - 1/,
  )
  assert.match(
    adminsPage,
    /isDisabled={!pageResult\.hasNext}[\s\S]*?handlePaginationClick\([\s\S]*?pageResult\.page \+ 1/,
  )
  assert.match(paginationComponent, /min-h-11 min-w-11/)
  assert.match(paginationComponent, /if \(isDisabled\)/)
})

test('Admin Accounts toolbar combines live search with an accessible status filter', () => {
  const toolbarStart = adminsPage.indexOf(
    'className="admin-accounts-toolbar"',
  )
  const searchEnd = adminsPage.indexOf('<div id="admin-accounts-results"')
  const toolbarMarkup = adminsPage.slice(toolbarStart, searchEnd)

  assert.match(adminsPage, /import \{ Input \} from ['"]@\/components\/ui\/input['"]/)
  assert.match(adminsPage, /from ['"]@\/components\/ui\/select['"]/)
  assert.match(toolbarMarkup, /<h2[^>]*>All admins<\/h2>/)
  assert.match(toolbarMarkup, /<Input[\s\S]*?type="search"[\s\S]*?id="searchAdmin"[\s\S]*?maxLength=\{100\}[\s\S]*?onChange=/)
  assert.match(adminsPage, /setTimeout\([\s\S]*?300/)
  assert.match(toolbarMarkup, /aria-label="Search by username"/)
  assert.match(toolbarMarkup, /<SelectItem value="all">All statuses<\/SelectItem>/)
  assert.match(toolbarMarkup, /<SelectItem value="active">Active<\/SelectItem>/)
  assert.match(toolbarMarkup, /<SelectItem value="inactive">Inactive<\/SelectItem>/)
  assert.match(toolbarMarkup, /onValueChange=\{\(status\) => updateRouteFilters\(\{ \.\.\.filters, status, page: 1 \}\)\}/)
  assert.match(adminsPage, /updateRouteFilters\(\{ \.\.\.filters, search: nextSearch, page: 1 \}\)/)
  assert.doesNotMatch(toolbarMarkup, /Search admin accounts|type="submit"|>Search<\/Button>/)
  assert.doesNotMatch(toolbarMarkup, /className="(?:form-control|btn )/)
  assert.match(
    styles,
    /\.superadmin-portal \.admin-accounts-search-field\s*\{[^}]*max-width:\s*280px;/,
  )
  assert.match(
    styles,
    /\.superadmin-portal \.admin-accounts-status-trigger\s*\{[^}]*min-height:\s*44px;/,
  )
  assert.match(
    styles,
    /\.admin-accounts-status-content \[data-slot="select-item"\]\s*\{[^}]*min-height:\s*44px;[^}]*cursor:\s*pointer;/,
  )
})

test('Admin Accounts search uses one compact focus ring', () => {
  assert.match(
    adminsPage,
    /className="admin-accounts-search-input admin-accounts-search-input--clearable"/,
  )
  assert.match(
    styles,
    /\.superadmin-portal \.admin-accounts-search-input:focus-visible\s*\{[^}]*border-color:\s*var\(--color-muted\);[^}]*box-shadow:\s*none;[^}]*outline:\s*1px solid var\(--color-muted\);[^}]*outline-offset:\s*1px;/,
  )
  assert.match(
    adminAccountsStyles,
    /\.superadmin-portal \.admin-accounts-search-field \.admin-accounts-search-input:focus-visible\s*\{[^}]*border-color:\s*var\(--color-muted\);[^}]*box-shadow:\s*none;[^}]*outline:\s*1px solid var\(--color-muted\);[^}]*outline-offset:\s*1px;/,
  )
  assert.match(
    styles,
    /\.superadmin-portal \.admin-accounts-search-field \.admin-accounts-search-input\.admin-accounts-search-input--clearable\s*\{[^}]*padding-right:\s*3rem;/,
  )
})

test('Admin Accounts count and pagination share a responsive results footer', () => {
  assert.match(
    adminsPage,
    /className="admin-accounts-footer"[\s\S]*?className="admin-accounts-count"[\s\S]*?<Pagination/,
  )
  assert.match(
    styles,
    /\.superadmin-portal \.admin-accounts-footer\s*\{[^}]*display:\s*grid;[^}]*grid-template-columns:\s*minmax\(0,\s*1fr\)\s+auto;[^}]*width:\s*100%;/,
  )
  assert.match(
    styles,
    /\.superadmin-portal \.admin-accounts-pagination\s*\{[^}]*width:\s*auto;[^}]*justify-self:\s*end;[^}]*justify-content:\s*flex-end;/,
  )
  assert.match(
    styles,
    /@media \(max-width: 520px\) \{[\s\S]*?\.superadmin-portal \.admin-accounts-footer\s*\{[^}]*grid-template-columns:\s*minmax\(0,\s*1fr\);/,
  )
})

test('count-free records footer keeps the pager at the right edge', () => {
  assert.match(
    styles,
    /\.superadmin-portal \.admin-accounts-pagination\s*\{[^}]*margin:\s*0 !important;/,
  )
  assert.match(
    styles,
    /\.superadmin-portal \.superadmin-records-footer--pagination-only\s*\{[^}]*display:\s*flex;[^}]*justify-content:\s*flex-end;/,
  )
  assert.match(
    adminAccountsStyles,
    /\.superadmin-portal \.admin-accounts-footer \.admin-accounts-pagination\s*\{[^}]*margin:\s*0 !important;/,
  )
  assert.match(
    adminAccountsStyles,
    /\.superadmin-portal \.superadmin-records-footer--pagination-only\s*\{[^}]*display:\s*flex;[^}]*justify-content:\s*flex-end;/,
  )
})

test('Admin records tables scroll within a keyboard-focusable region', () => {
  assert.match(adminRecordsPage, /role="region"[\s\S]*?tabIndex={0}/)
  assert.match(
    styles,
    /\.superadmin-portal \.superadmin-admin-records-table-region\s*\{[^}]*max-width:\s*100%;[^}]*overflow-x:\s*auto;/,
  )
  assert.match(
    styles,
    /\.superadmin-portal \.superadmin-admin-records-table-region:focus-visible\s*\{[^}]*outline:\s*3px solid var\(--color-focus\);/,
  )
})

test('Admin record controls retain tap targets and profile fields reflow on mobile', () => {
  const adminMobileStyles = styles.slice(
    styles.indexOf(
      '@media (max-width: 520px)',
      styles.indexOf('.superadmin-portal .superadmin-admin-records-profile__group dl'),
    ),
  )
  const adminControlStyles = styles.slice(
    styles.indexOf('.superadmin-portal .superadmin-admin-records-header .btn'),
  )

  assert.match(
    adminControlStyles,
    /\.superadmin-portal \.superadmin-admin-records-header \.btn\s*\{[^}]*min-height:\s*44px;/,
  )
  assert.match(
    styles,
    /\.superadmin-portal \.superadmin-admin-records-page \.btn:focus-visible\s*\{[^}]*outline:\s*3px solid var\(--color-focus\);/,
  )
  assert.match(
    adminMobileStyles,
    /\.superadmin-portal \.superadmin-admin-records-profile__group dl\s*\{[^}]*grid-template-columns:\s*minmax\(0,\s*1fr\);/,
  )
})

test('Gamified activity tables stay bounded and keyboard-scrollable', () => {
  assert.match(
    gamifiedPage,
    /containerProps=\{\{[\s\S]*?role: 'region',[\s\S]*?tabIndex: 0,[\s\S]*?onKeyDown: handleScrollKeys/,
  )
  assert.match(
    styles,
    /\.superadmin-portal \.superadmin-gamified-table-region\s*\{[^}]*max-width:\s*100%;[^}]*overflow-x:\s*auto;[^}]*overflow-y:\s*hidden;/,
  )
  assert.match(
    styles,
    /\.superadmin-portal \.superadmin-gamified-table-region:focus-visible\s*\{[^}]*outline:\s*3px solid var\(--color-focus\);/,
  )
})

test('role sidebar menus reset inherited list spacing', () => {
  assert.match(
    styles,
    /body\.role-shell \.role-sidebar \.role-sidebar-menu\s*\{[^}]*margin:\s*0;[^}]*padding:\s*0;[^}]*list-style:\s*none;[^}]*gap:\s*var\(--space-1\);/,
  )
})
