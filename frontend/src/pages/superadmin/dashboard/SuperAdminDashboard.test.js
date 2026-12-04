import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import test from 'node:test'

const dashboardSource = await readFile(
  new URL('./SuperAdminDashboard.jsx', import.meta.url),
  'utf8',
)
const themeSource = await readFile(
  new URL('../../../index.css', import.meta.url),
  'utf8',
)
const entrySource = await readFile(
  new URL('../../../main.jsx', import.meta.url),
  'utf8',
)
const portalStyles = await readFile(
  new URL('../../../../../static/css/superadmin.css', import.meta.url),
  'utf8',
)

test('dashboard Notifications uses a bell without changing the attendance icon', () => {
  const notificationSummary = dashboardSource.match(
    /<summary\b[^>]*>([\s\S]*?)<\/summary>/,
  )?.[1]

  assert.ok(notificationSummary, 'Expected a Notifications summary')
  assert.match(notificationSummary, /<Bell aria-hidden="true" size=\{18\} \/>/)
  assert.match(notificationSummary, /<span>Notifications<\/span>/)
  assert.doesNotMatch(notificationSummary, /CalendarCheck2/)
  assert.match(dashboardSource, /attendance:\s*CalendarCheck2/)
})

test('dashboard search keeps an accessible label without showing it visually', () => {
  const searchLabel = dashboardSource.match(
    /<label\s+className="([^"]+)"\s+htmlFor="dashboard-search"\s*>([\s\S]*?)<\/label>/,
  )

  assert.ok(searchLabel, 'Expected a label associated with dashboard search')
  assert.ok(searchLabel[1].split(/\s+/).includes('visually-hidden'))
  assert.equal(searchLabel[2].trim(), 'Search dashboard')
})

test('dashboard composes existing shadcn cards without replacing semantic sections', () => {
  assert.match(
    dashboardSource,
    /import\s*\{[\s\S]*?\bCard\b[\s\S]*?\bCardContent\b[\s\S]*?\bCardHeader\b[\s\S]*?\}\s*from '\.\.\/\.\.\/\.\.\/components\/ui\/card'/,
  )

  for (const className of [
    'dashboard-metric',
    'dashboard-chart dashboard-chart--enrollment',
    'dashboard-chart dashboard-chart--attendance',
    'recent-activity dashboard-panel',
    'learning-leaderboard dashboard-panel',
    'dashboard-chart dashboard-chart--classes',
  ]) {
    assert.ok(
      dashboardSource.includes(`<Card className="${className}">`),
      `Expected ${className} to use the shared Card primitive`,
    )
  }

  assert.ok(dashboardSource.includes('<CardHeader'))
  assert.ok(dashboardSource.includes('<CardContent'))
  assert.ok(dashboardSource.includes('<article'))
  assert.ok(dashboardSource.includes('<section'))
})

test('dashboard search uses the shadcn Input and keeps native Notifications disclosure', () => {
  assert.match(
    dashboardSource,
    /import\s*\{\s*Input\s*\}\s*from '\.\.\/\.\.\/\.\.\/components\/ui\/input'/,
  )
  assert.match(
    dashboardSource,
    /<Input\s+id="dashboard-search"\s+type="search"[\s\S]*?aria-controls="dashboard-data"[\s\S]*?value=\{search\}[\s\S]*?onChange=\{\(event\) => onSearchChange\(event\.target\.value\)\}/,
  )
  assert.match(
    dashboardSource,
    /<details\s+className="dashboard-notifications"[\s\S]*?onToggle=\{handleNotificationsToggle\}\s*>/,
  )
  assert.match(
    dashboardSource,
    /<summary\b[^>]*>[\s\S]*?<span>Notifications<\/span>/,
  )
})

test('dashboard Notifications disclosure loads the scoped alert feed on open', () => {
  assert.match(
    dashboardSource,
    /import\s*\{[\s\S]*?getSuperAdminNotifications[\s\S]*?markSuperAdminNotificationRead[\s\S]*?\}\s*from '\.\.\/\.\.\/\.\.\/features\/superadmin\/dashboard\/superAdminNotifications\.js'/,
  )
  assert.match(
    dashboardSource,
    /<details\s+className="dashboard-notifications"\s+onToggle=\{handleNotificationsToggle\}\s*>/,
  )
  assert.match(dashboardSource, /getSuperAdminNotifications\(cursor\)/)
  assert.match(dashboardSource, /loadNotifications\(page\.next_cursor, true\)/)
  assert.match(dashboardSource, /markSuperAdminNotificationRead\(/)
  assert.match(dashboardSource, /Loading notifications/)
  assert.match(dashboardSource, /No operational alerts yet/)
  assert.match(dashboardSource, /Notifications are unavailable/)
  assert.match(dashboardSource, /Scheduled for/)
  assert.doesNotMatch(dashboardSource, /dangerouslySetInnerHTML/)
})

test('notification panel aligns to the viewport in the narrow toolbar grid', () => {
  assert.match(
    portalStyles,
    /@media \(max-width: 520px\) \{[\s\S]*?\.superadmin-dashboard \.dashboard-notifications__panel\s*\{\s*right:\s*calc\(100% - 100vw \+ var\(--space-8\)\);/,
  )
  assert.match(
    portalStyles,
    /\.superadmin-dashboard \.dashboard-notifications\s*\{\s*min-width:\s*0;\s*\}\s*\.superadmin-dashboard \.dashboard-notifications summary\s*\{\s*width:\s*100%;\s*min-width:\s*0;\s*flex-wrap:\s*wrap;/,
  )
})

test('dashboard Notifications panel has a close button and holds the unread count', () => {
  const summary = dashboardSource.match(/<summary\b[^>]*>([\s\S]*?)<\/summary>/)[1]

  assert.doesNotMatch(summary, /unread/)
  assert.match(dashboardSource, /aria-label="Close notifications"/)
  assert.match(dashboardSource, /dashboard-notifications__header[\s\S]*?dashboard-notifications__unread-count/)
})

test('dashboard welcome uses documented light surface and readable text colors', () => {
  const welcomeStyles = portalStyles.match(
    /\.superadmin-dashboard \.dashboard-welcome\s*\{([^}]*)\}/,
  )?.[1]
  const titleStyles = portalStyles.match(
    /\.superadmin-dashboard \.dashboard-welcome h1\s*\{([^}]*)\}/,
  )?.[1]
  const descriptionStyles = portalStyles.match(
    /\.superadmin-dashboard \.dashboard-welcome > div > p\s*\{([^}]*)\}/,
  )?.[1]

  assert.ok(welcomeStyles, 'Expected dashboard welcome styles')
  assert.match(welcomeStyles, /background:\s*var\(--color-info-surface\)/)
  assert.doesNotMatch(welcomeStyles, /background-image:/)
  assert.match(titleStyles ?? '', /color:\s*var\(--color-ink\)/)
  assert.match(descriptionStyles ?? '', /color:\s*var\(--color-muted\)/)
})

test('dashboard Card slots keep ICARE spacing and leave chart tooltips unclipped', () => {
  assert.match(
    portalStyles,
    /\.superadmin-dashboard \[data-slot="card"\]\.dashboard-panel\s*\{[^}]*padding:\s*0;[^}]*gap:\s*0;/,
  )
  assert.match(
    portalStyles,
    /\.superadmin-dashboard \[data-slot="card"\]\.dashboard-chart\s*\{[^}]*overflow:\s*visible;/,
  )
  assert.match(
    portalStyles,
    /\.superadmin-dashboard \.dashboard-metric__article,\s*\.superadmin-dashboard \.dashboard-chart__article\s*\{[^}]*display:\s*flex;[^}]*flex-direction:\s*column;/,
  )
  assert.match(
    portalStyles,
    /\.superadmin-dashboard \.dashboard-metric__content\[data-slot="card-content"\]\s*\{[^}]*display:\s*flex;[^}]*padding:\s*0;[^}]*flex-direction:\s*column;/,
  )
  assert.match(
    portalStyles,
    /\.superadmin-dashboard \.dashboard-chart__content\[data-slot="card-content"\],\s*\.superadmin-dashboard \.dashboard-panel__content\[data-slot="card-content"\]\s*\{[^}]*padding:\s*0;/,
  )
})

test('dashboard graphs use shadcn chart containers, labeled axes, tooltips, and a legend', () => {
  assert.ok(dashboardSource.includes('<ChartContainer'), 'Expected charts to use the shared chart container')
  assert.ok(dashboardSource.includes('<ChartTooltipContent'), 'Expected formatted chart tooltips')
  assert.ok(dashboardSource.includes('<ChartLegendContent'), 'Expected the shared chart legend')
  assert.ok(dashboardSource.includes("labelFormatter={(label) => `Enrollment in ${label}`}"), 'Expected a contextual enrollment tooltip label')
  assert.ok(dashboardSource.includes("value: 'Enrollment month'"), 'Expected an enrollment x-axis label')
  assert.ok(dashboardSource.includes("value: 'Enrolled students'"), 'Expected an enrollment y-axis label')
  assert.ok(dashboardSource.includes('nameKey="label"'), 'Expected attendance legend labels')
  assert.doesNotMatch(dashboardSource, /<Tooltip\s*\/>/)
})

test('student metric shows its sparkline only when enrollment history has multiple points', () => {
  assert.ok(
    /history=\{key === 'students' && enrollment\.length > 1 \? enrollment : null\}/.test(dashboardSource),
    'Expected only the student metric to use supported enrollment history',
  )
  assert.ok(dashboardSource.includes('function MetricSparkline({ data })'), 'Expected a dedicated sparkline')
  assert.ok(dashboardSource.includes('<MetricSparkline data={history} />'), 'Expected the metric to render its history')
})

test('attendance donut center does not block chart hover tooltips', () => {
  const centerStyles = portalStyles.match(
    /\.superadmin-portal \.attendance-donut__center\s*\{([^}]*)\}/,
  )?.[1]

  assert.ok(centerStyles, 'Expected a style rule for the donut center overlay')
  assert.match(centerStyles, /pointer-events:\s*none;/)
})

test('class chart tooltip does not repeat the class label prefix', () => {
  assert.ok(
    dashboardSource.includes('labelFormatter={(label) => label}'),
    'Expected the tooltip to display the class label without adding another prefix',
  )
})

test('shadcn theme tokens use ICARE surfaces and the sampled brand chart palette', () => {
  const expectedTokens = [
    /--background:\s*var\(--color-surface\)/,
    /--foreground:\s*var\(--color-text\)/,
    /--card:\s*var\(--color-canvas\)/,
    /--primary:\s*var\(--color-primary\)/,
    /--border:\s*var\(--color-border\)/,
    /--chart-1:\s*#3a82fc/i,
    /--chart-2:\s*#3fc249/i,
    /--chart-3:\s*#b42318/i,
    /--chart-4:\s*#fdc003/i,
    /--chart-5:\s*#9e36b1/i,
  ]

  for (const token of expectedTokens) {
    assert.ok(token.test(themeSource), `Expected ICARE token ${token}`)
  }
  assert.ok(!themeSource.includes('@fontsource-variable/geist'), 'Expected the documented system font stack')
})

test('the dashboard keeps ICARE light tokens without a runtime theme provider', () => {
  assert.ok(themeSource.includes('color-scheme: light;'), 'Expected the shadcn tokens to stay in ICARE light mode')
  assert.ok(!entrySource.includes('next-themes'), 'Expected no client theme script for the fixed light palette')
  assert.ok(!entrySource.includes('<ThemeProvider'), 'Expected the React tree to render without a runtime theme provider')
})
