import assert from 'node:assert/strict'
import test from 'node:test'
import { readFile } from 'node:fs/promises'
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
const [
  { AdminShell },
  { SuperAdminShell },
  { TeacherShell },
  { StudentShell },
  { RoleShellLayout },
  { SidebarProvider },
] = await Promise.all([
  viteServer.ssrLoadModule('/src/components/admin/AdminShell.jsx'),
  viteServer.ssrLoadModule('/src/components/superadmin/SuperAdminShell.jsx'),
  viteServer.ssrLoadModule('/src/components/teacher/TeacherShell.jsx'),
  viteServer.ssrLoadModule('/src/components/student/StudentShell.jsx'),
  viteServer.ssrLoadModule('/src/components/shared/RoleShell.jsx'),
  viteServer.ssrLoadModule('/src/components/ui/sidebar.jsx'),
])
const { ROLE_NAVIGATION } = await viteServer.ssrLoadModule(
  '/src/components/shared/roleNavigation.js',
)

const mobileHookSource = await readFile(
  new URL('../../hooks/use-mobile.js', import.meta.url),
  'utf8',
)

test.after(async () => viteServer.close())

function renderShell(Shell, props) {
  const previousWindow = globalThis.window
  const previousDocument = globalThis.document
  globalThis.window = {
    matchMedia: () => ({ matches: false }),
  }
  globalThis.document = {
    querySelector: () => ({
      getAttribute: () => 'test-csrf-token',
    }),
  }

  try {
    return renderToStaticMarkup(
      createElement(Shell, props, createElement('p', null, 'Page content')),
    )
  } finally {
    if (previousWindow === undefined) delete globalThis.window
    else globalThis.window = previousWindow
    if (previousDocument === undefined) delete globalThis.document
    else globalThis.document = previousDocument
  }
}

function renderShellAtWidth(Shell, props, width) {
  const previousWindow = globalThis.window
  const previousDocument = globalThis.document
  globalThis.window = {
    matchMedia: (query) => {
      const maxWidth = Number(query.match(/max-width:\s*(\d+)px/)?.[1])
      return { matches: Number.isFinite(maxWidth) && width <= maxWidth }
    },
  }
  globalThis.document = {
    querySelector: () => ({
      getAttribute: () => 'test-csrf-token',
    }),
  }

  try {
    return renderToStaticMarkup(createElement(Shell, props))
  } finally {
    if (previousWindow === undefined) delete globalThis.window
    else globalThis.window = previousWindow
    if (previousDocument === undefined) delete globalThis.document
    else globalThis.document = previousDocument
  }
}

function renderRoleShellLayout(layoutProps) {
  const previousWindow = globalThis.window
  const previousDocument = globalThis.document
  globalThis.window = {
    matchMedia: () => ({ matches: false }),
  }
  globalThis.document = {
    querySelector: () => ({
      getAttribute: () => 'test-csrf-token',
    }),
  }

  try {
    return renderToStaticMarkup(
      createElement(
        SidebarProvider,
        { defaultOpen: true, persistState: false, keyboardShortcut: null },
        createElement(
          RoleShellLayout,
          {
            roleConfig: ROLE_NAVIGATION.Teacher,
            activePage: 'announcements',
            desktopExpanded: true,
            mobileOpen: false,
            isMobile: false,
            ...layoutProps,
          },
          createElement('p', null, 'Page content'),
        ),
      ),
    )
  } finally {
    if (previousWindow === undefined) delete globalThis.window
    else globalThis.window = previousWindow
    if (previousDocument === undefined) delete globalThis.document
    else globalThis.document = previousDocument
  }
}

test('Admin shell keeps profile access out of the sidebar and protects logout', () => {
  const markup = renderShell(AdminShell, { activePage: 'profile' })

  assert.match(markup, /data-slot="sidebar-wrapper"/)
  assert.match(markup, /role="complementary"[^>]*aria-label="Admin sidebar"/)
  assert.match(markup, /<nav[^>]*aria-label="Admin navigation"/)
  assert.doesNotMatch(markup, /href="\/admin\/profile"/)
  assert.doesNotMatch(markup, /View Profile/)
  assert.match(markup, /<form action="\/logout" method="post">/)
  assert.match(
    markup,
    /name="csrf_token" value="test-csrf-token"/,
  )
  assert.match(markup, /<main[^>]*id="main-content"[^>]*>.*Page content/)
})

test('Super Admin shell retains its brand, navigation, and protected logout', () => {
  const markup = renderShell(SuperAdminShell, { activePage: 'gamified' })

  assert.match(markup, /aria-label="Super Admin sidebar"/)
  assert.match(markup, /role="complementary"/)
  assert.match(markup, /style="--sidebar-width:250px;--sidebar-width-icon:76px"/)
  assert.match(markup, /src="\/static\/icare-logo3\.png"/)
  assert.match(markup, /href="\/super_admin\/gamified"[^>]*aria-current="page"/)
  assert.doesNotMatch(markup, /href="\/admin_students"/)
  assert.match(markup, /<form action="\/logout" method="post">/)
  assert.match(markup, /name="csrf_token" value="test-csrf-token"/)
})

test('Super Admin Account sits before Settings and is marked when current', () => {
  const markup = renderShell(SuperAdminShell, { activePage: 'account' })

  assert.match(
    markup,
    /href="\/super_admin\/account"[^>]*aria-current="page"[^>]*>[\s\S]*?Account/,
  )
  assert.ok(
    markup.indexOf('href="/super_admin/account"')
      < markup.indexOf('href="/super_admin/settings"'),
  )
})

test('Super Admin Settings destination is active and existing groups remain', () => {
  const markup = renderShell(SuperAdminShell, { activePage: 'activityLog' })
  const settingsItem = [...markup.matchAll(/<li\b[^>]*>[\s\S]*?<\/li>/g)]
    .map(([item]) => item)
    .find((item) => item.includes('href="/super_admin/settings"'))

  assert.ok(settingsItem)
  assert.match(settingsItem, /<a href="\/super_admin\/settings"/)
  assert.doesNotMatch(
    settingsItem,
    /Coming soon|aria-label="Settings, Coming soon"|\sdisabled(?:\s|=|>)/,
  )
  const settingsMarkup = renderShell(
    SuperAdminShell,
    { activePage: 'settings' },
  )
  assert.match(
    settingsMarkup,
    /href="\/super_admin\/settings"[^>]*aria-current="page"[^>]*>[\s\S]*?Settings/,
  )
  assert.match(markup, /data-sidebar="group-label"[^>]*>System Management/)
  assert.match(markup, /href="\/super_admin\/activity-log"[^>]*aria-current="page"/)
  assert.match(markup, /data-sidebar="group-label"[^>]*>Help &amp; Support/)
  assert.match(markup, /data-sidebar="group-label"[^>]*>Learning &amp; Games/)
  assert.match(markup, /data-sidebar="group-label"[^>]*>Communication/)
  assert.doesNotMatch(markup, /Register Admin/)
  const helpFeedbackMarkup = renderShell(
    SuperAdminShell,
    { activePage: 'helpFeedback' },
  )
  assert.match(
    helpFeedbackMarkup,
    /href="\/help-feedback"[^>]*aria-current="page"[^>]*>[\s\S]*?Help &amp; Feedback/,
  )
  const announcementMarkup = renderShell(
    SuperAdminShell,
    { activePage: 'announcements' },
  )
  assert.match(
    announcementMarkup,
    /href="\/super_admin\/announcements"[^>]*aria-current="page"/,
  )
})

test('Games & Activities is an active Super Admin link only', () => {
  const markup = renderShell(
    SuperAdminShell,
    { activePage: 'gamesActivities' },
  )
  const catalogItem = [...markup.matchAll(/<li\b[^>]*>[\s\S]*?<\/li>/g)]
    .map(([item]) => item)
    .find((item) => item.includes('href="/super_admin/games-activities"'))

  assert.ok(catalogItem)
  assert.match(
    catalogItem,
    /href="\/super_admin\/games-activities"[^>]*aria-current="page"[^>]*>[\s\S]*?Games &amp; Activities/,
  )
  assert.doesNotMatch(catalogItem, /Coming soon/)

  for (const Shell of [AdminShell, TeacherShell, StudentShell]) {
    assert.doesNotMatch(
      renderShell(Shell, { activePage: 'gamesActivities' }),
      /href="\/super_admin\/games-activities"/,
    )
  }
})

test('every role uses the mobile drawer at 768px and the sidebar above it', () => {
  for (const Shell of [SuperAdminShell, AdminShell, TeacherShell, StudentShell]) {
    for (const [width, isDrawer] of [[768, true], [769, false]]) {
      const markup = renderShellAtWidth(Shell, { activePage: 'dashboard' }, width)
      const menuTrigger = markup.match(
        /<button\b(?=[^>]*class="[^"]*\bfloating-btn\b)[^>]*>/,
      )?.[0]

      assert.ok(menuTrigger)
      assert.equal(/\shidden(?:="")?(?:\s|>)/.test(menuTrigger), !isDrawer)
      // The visible word "Menu" is the accessible name, so no label overrides it.
      assert.doesNotMatch(menuTrigger, /aria-label=/)
    }
  }
  assert.match(mobileHookSource, /MOBILE_BREAKPOINT = 769\b/)
})

test('Super Admin Messages links to its exact route and marks the active page', () => {
  const markup = renderShell(SuperAdminShell, { activePage: 'messages' })
  const messagesItem = [...markup.matchAll(/<li\b[^>]*>[\s\S]*?<\/li>/g)]
    .map(([item]) => item)
    .find((item) => item.includes('href="/super_admin/messages"'))

  assert.ok(messagesItem)
  assert.match(
    messagesItem,
    /<a href="\/super_admin\/messages"[^>]*aria-current="page"[^>]*>[\s\S]*?Messages/,
  )
  assert.doesNotMatch(messagesItem, /Coming soon/)

  for (const Shell of [AdminShell, TeacherShell, StudentShell]) {
    const otherRoleMarkup = renderShell(Shell, { activePage: 'messages' })
    assert.doesNotMatch(otherRoleMarkup, /href="\/super_admin\/messages"/)
  }
})

test('all role sidebars link to Help & Feedback and mark it active', () => {
  for (const Shell of [AdminShell, TeacherShell, StudentShell]) {
    const markup = renderShell(Shell, { activePage: 'helpFeedback' })
    assert.match(
      markup,
      /href="\/help-feedback"[^>]*aria-current="page"[^>]*>[\s\S]*?Help &amp; Feedback/,
    )
  }
})

test('logout menu uses project-owned list styling for icon alignment', () => {
  const markup = renderShell(SuperAdminShell, { activePage: 'dashboard' })
  const logoutForm = markup.match(
    /<form action="\/logout" method="post">[\s\S]*?<\/form>/,
  )?.[0]
  const logoutMenu = logoutForm?.match(/<ul\b[^>]*>/)?.[0]

  assert.ok(logoutMenu)
  assert.match(logoutMenu, /class="[^"]*\brole-sidebar-menu\b/)
  assert.doesNotMatch(logoutMenu, /class="[^"]*\bnav\b/)
})

test('all role sidebars use project classes instead of Bootstrap navigation classes', () => {
  for (const Shell of [AdminShell, SuperAdminShell, TeacherShell, StudentShell]) {
    const markup = renderShell(Shell, { activePage: 'dashboard' })
    const classes = [...markup.matchAll(/\bclass=(["'])(.*?)\1/g)]
      .flatMap(([, , value]) => value.split(/\s+/))

    assert.ok(classes.includes('role-sidebar-link'))
    assert.ok(classes.includes('role-sidebar-item'))
    assert.ok(classes.includes('role-sidebar-link__label'))
    assert.deepEqual(
      classes.filter((name) => ['nav', 'nav-item', 'nav-link'].includes(name)),
      [],
    )
  }
})

test('Teacher shell uses shared navigation and preserves its existing destinations', () => {
  const markup = renderShell(TeacherShell, { activePage: 'attendance' })

  assert.match(markup, /aria-label="Teacher sidebar"/)
  assert.match(markup, /src="\/static\/icare_logo2\.png"/)
  assert.match(
    markup,
    /href="\/teacher\/attendance\/calendar"[^>]*aria-current="page"/,
  )
  assert.match(markup, /href="\/teacher\/students"/)
  assert.match(markup, /href="\/teacher\/reports"/)
  assert.match(markup, /href="\/teacher_Progress"/)
  assert.match(markup, /<form action="\/logout" method="post">/)
  assert.match(markup, /name="csrf_token" value="test-csrf-token"/)
})

test('role navigation toggle exposes its desktop expanded state', () => {
  const markup = renderShell(TeacherShell, { activePage: 'dashboard' })

  assert.match(
    markup,
    /aria-label="Collapse navigation" aria-controls="sidebar" aria-expanded="true"/,
  )
})

test('role sidebar provider options do not leak onto its DOM wrapper', () => {
  const originalConsoleError = console.error
  const consoleErrors = []
  console.error = (...messages) => {
    consoleErrors.push(messages.join(' '))
  }

  try {
    renderShell(SuperAdminShell, { activePage: 'dashboard' })
  } finally {
    console.error = originalConsoleError
  }

  assert.doesNotMatch(
    consoleErrors.join('\n'),
    /openMobile|persistState|keyboardShortcut/,
  )
})

test('shared role navigation uses Sidebar primitives and keeps active destinations', () => {
  const markup = renderShell(TeacherShell, { activePage: 'attendance' })

  const triggerContents = [
    ...markup.matchAll(
      /<button\b[^>]*data-slot="sidebar-trigger"[^>]*>([\s\S]*?)<\/button>/g,
    ),
  ].map(([, contents]) => contents)

  assert.equal(triggerContents.length, 2)
  assert.match(triggerContents[0], /lucide-menu/)
  assert.match(triggerContents[0], />Menu<\/span>/)
  assert.match(triggerContents[1], /lucide-panel-left/)
  assert.deepEqual(
    triggerContents.map((contents) => [...contents.matchAll(/<svg\b/g)].length),
    [1, 1],
  )
  assert.match(markup, /data-sidebar="header"/)
  assert.match(markup, /data-sidebar="content"/)
  assert.match(markup, /data-sidebar="group-label"[^>]*>Teaching/)
  assert.match(markup, /data-sidebar="menu"/)
  assert.match(markup, /data-sidebar="menu-item"/)
  assert.match(markup, /data-sidebar="menu-button"/)
  assert.match(
    markup,
    /href="\/teacher\/attendance\/calendar"[^>]*aria-current="page"/,
  )
})

test('Student shell uses the shared navigation and keeps its dashboard destination', () => {
  const markup = renderShell(StudentShell, { activePage: 'dashboard' })

  assert.match(markup, /aria-label="Student sidebar"/)
  assert.match(markup, /src="\/static\/icare_logo2\.png"/)
  assert.match(markup, /aria-label="Student navigation"/)
  assert.match(markup, /href="\/Dashboard"[^>]*aria-current="page"/)
  assert.doesNotMatch(markup, /href="\/colors"/)
  assert.match(markup, /<form action="\/logout" method="post">/)
  assert.match(markup, /name="csrf_token" value="test-csrf-token"/)
})

test('all four role shells link to the published announcement audience page', () => {
  for (const Shell of [AdminShell, TeacherShell, StudentShell]) {
    const markup = renderShell(Shell, { activePage: 'announcements' })
    assert.match(markup, /href="\/announcements"[^>]*aria-current="page"/)
    assert.match(markup, /Announcements/)
  }
})

test('role shell shows a profile unread count with an accessible link name', () => {
  const markup = renderRoleShellLayout({ unreadCount: 3 })

  assert.match(markup, /aria-label="Announcements, 3 unread"/)
  assert.match(markup, /role-sidebar-unread-count[^>]*>3<\/span>/)
})

test('role shell caps the visible unread badge while naming the full count', () => {
  const markup = renderRoleShellLayout({ unreadCount: 100 })

  assert.match(markup, /aria-label="Announcements, 100 unread"/)
  assert.match(markup, /role-sidebar-unread-count[^>]*>99\+<\/span>/)
})

test('every role shell links the Privacy Notice from the page footer, not the sidebar', () => {
  for (const Shell of [SuperAdminShell, AdminShell, TeacherShell, StudentShell]) {
    const markup = renderShell(Shell, { activePage: 'dashboard' })
    const footer = markup.match(/<footer class="role-page-footer">[\s\S]*?<\/footer>/)?.[0]

    assert.match(footer ?? '', /<a href="\/privacy-notice">Privacy Notice<\/a>/)
    assert.doesNotMatch(footer, /<form|<button/)
    assert.equal(markup.match(/href="\/privacy-notice"/g).length, 1)
    assert.ok(markup.indexOf('Page content') < markup.indexOf('role-page-footer'))
  }
})
