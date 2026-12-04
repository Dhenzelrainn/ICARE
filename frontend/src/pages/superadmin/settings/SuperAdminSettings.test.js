import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import test from 'node:test'
import path from 'node:path'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { fileURLToPath } from 'node:url'
import { createServer } from 'vite'

const frontendRoot = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  '../../../..',
)
const viteServer = await createServer({
  root: frontendRoot,
  configFile: path.join(frontendRoot, 'vite.config.js'),
  logLevel: 'silent',
  server: { middlewareMode: true },
})
const {
  default: SuperAdminSettings,
  GeneralSettingsSection,
  NotificationsSettingsSection,
} = await viteServer.ssrLoadModule(
  '/src/pages/superadmin/settings/SuperAdminSettings.jsx',
)
const { IntegrationsSettingsView } = await viteServer.ssrLoadModule(
  '/src/pages/superadmin/settings/IntegrationsSettings.jsx',
)
const integrationsSource = await readFile(
  new URL('./IntegrationsSettings.jsx', import.meta.url),
  'utf8',
)
const { isIntegrationStatuses } = await viteServer.ssrLoadModule(
  '/src/features/superadmin/settings/integrationStatus.js',
)
const retentionHelpers = await viteServer.ssrLoadModule(
  '/src/features/superadmin/settings/helpFeedbackRetention.js',
)
const preferenceSource = await readFile(
  new URL('../../../features/superadmin/settings/notificationPreferences.js', import.meta.url),
  'utf8',
)
const {
  getNotificationPreference,
  notificationToastId,
  notifyNotificationSaveState,
  saveNotificationPreference,
  shouldReloadNotificationPreference,
} = await viteServer.ssrLoadModule(
  '/src/features/superadmin/settings/notificationPreferences.js',
)
const pageSource = await readFile(
  new URL('./SuperAdminSettings.jsx', import.meta.url),
  'utf8',
)
const appSource = await readFile(
  new URL('../../../App.jsx', import.meta.url),
  'utf8',
)

test.after(async () => viteServer.close())

function renderSettingsAtHash(hash) {
  const previousWindow = globalThis.window
  globalThis.window = { location: { hash } }

  try {
    return renderToStaticMarkup(createElement(SuperAdminSettings))
  } finally {
    if (previousWindow === undefined) {
      delete globalThis.window
    } else {
      globalThis.window = previousWindow
    }
  }
}

test('Data Management identifies retention and announces policy loading', () => {
  const markup = renderSettingsAtHash('#data-management')

  assert.match(markup, /<section[^>]*aria-labelledby="settings-title"/)
  assert.match(markup, /<h1 id="settings-title">Settings<\/h1>/)
  assert.match(markup, /Audit event retention/)
  assert.match(markup, /role="status"/)
  assert.match(markup, /Loading Settings audit retention policy/)
  assert.match(markup, /data-slot="card"/)
})

test('Settings shows six ordered destinations and marks no category unavailable', () => {
  const markup = renderToStaticMarkup(createElement(SuperAdminSettings))
  const categories = [
    'General',
    'Security &amp; Access',
    'System Operations',
    'Data Management',
    'Integrations',
    'Notifications',
  ]
  const positions = categories.map((category) => markup.indexOf(category))
  const settingsNav = markup.match(
    /<nav\b[^>]*aria-label="Settings sections"[^>]*>([\s\S]*?)<\/nav>/,
  )?.[1]
  const navItems = [...(settingsNav ?? '').matchAll(/<li\b[^>]*>([\s\S]*?)<\/li>/g)]
    .map((item) => item[1])
  const destinations = [
    '#general',
    '#security-access',
    '#system-operations',
    '#data-management',
    '#integrations',
    '#notifications',
  ]

  assert.match(markup, /<nav[^>]*aria-label="Settings sections"/)
  assert.ok(positions.every((position) => position >= 0))
  assert.deepEqual(positions, [...positions].sort((first, second) => first - second))
  assert.equal(navItems.length, categories.length)
  assert.match(
    markup,
    /<a[^>]*href="#general"[^>]*aria-current="location"/,
  )
  assert.deepEqual(
    [...(settingsNav ?? '').matchAll(/href="(#[^"]+)"/g)]
      .map((match) => match[1]),
    destinations,
  )
  assert.doesNotMatch(markup, /Coming soon|data-status="coming-soon"/)
  assert.equal((settingsNav?.match(/<a\b/g) ?? []).length, 6)
})

test('Settings renders only the category selected by the URL hash', () => {
  const categories = [
    ['general', 'General'],
    ['security-access', 'Security &amp; Access'],
    ['system-operations', 'System Operations'],
    ['data-management', 'Data Management'],
    ['integrations', 'Integrations'],
    ['notifications', 'Notifications'],
  ]

  for (const [id, label] of categories) {
    const markup = renderSettingsAtHash(`#${id}`)
    const headings = [...markup.matchAll(/<h2[^>]*>([\s\S]*?)<\/h2>/g)]
      .map((match) => match[1])

    assert.deepEqual(headings, [label], `${label} is the only rendered category`)
    assert.equal(
      (markup.match(/class="settings-content__section/g) ?? []).length,
      1,
    )
    assert.match(markup, new RegExp(`<section[^>]*id="${id}"`))
    assert.match(
      markup,
      new RegExp(`href="#${id}"[^>]*aria-current="location"`),
    )
  }
})

test('Notifications groups the event catalog and keeps unsupported events non-interactive', () => {
  const markup = renderToStaticMarkup(createElement(NotificationsSettingsSection, {
    result: { state: 'ready', enabled: true },
    saveState: 'idle',
    onToggle() {},
    onRetry() {},
  }))
  const groupLabels = [...markup.matchAll(
    /<h4 id="notification-group-[^"]+">([\s\S]*?)<\/h4>/g,
  )].map((match) => match[1])

  assert.deepEqual(groupLabels, [
    'Security &amp; Access',
    'System Health',
    'Data Management',
    'Maintenance',
  ])
  assert.match(markup, /Retention-change alerts/)
  assert.match(markup, /Receive an in-app alert after a Settings audit-retention policy change commits\./)
  assert.equal((markup.match(/Coming soon/g) ?? []).length, 5)
  assert.equal((markup.match(/role="switch"/g) ?? []).length, 1)
  assert.match(markup, /aria-labelledby="notification-retention-label"/)
  assert.match(markup, /aria-describedby="notification-retention-description"/)
  const eventRows = [...markup.matchAll(
    /<li class="settings-notification-row">([\s\S]*?)<\/li>/g,
  )].map((match) => match[1])
  assert.equal(eventRows.length, 6)
  for (const row of eventRows.filter((_, index) => index !== 4)) {
    assert.doesNotMatch(row, /<button|role="switch"/)
  }
})

test('Notifications shows loading and unavailable inline while save feedback uses shadcn toast', () => {
  const loading = renderToStaticMarkup(createElement(NotificationsSettingsSection, {
    result: { state: 'loading', enabled: null },
    saveState: 'idle',
    onToggle() {},
    onRetry() {},
  }))
  const unavailable = renderToStaticMarkup(createElement(NotificationsSettingsSection, {
    result: { state: 'unavailable', enabled: null },
    saveState: 'idle',
    onToggle() {},
    onRetry() {},
  }))
  const saved = renderToStaticMarkup(createElement(NotificationsSettingsSection, {
    result: { state: 'ready', enabled: true },
    saveState: 'saved',
    onToggle() {},
    onRetry() {},
  }))
  const saving = renderToStaticMarkup(createElement(NotificationsSettingsSection, {
    result: { state: 'ready', enabled: true },
    saveState: 'saving',
    onToggle() {},
    onRetry() {},
  }))
  const failed = renderToStaticMarkup(createElement(NotificationsSettingsSection, {
    result: { state: 'ready', enabled: true },
    saveState: 'error',
    onToggle() {},
    onRetry() {},
  }))

  assert.match(loading, /role="status"/)
  assert.match(loading, /Loading retention-change alert preference/)
  assert.doesNotMatch(loading, /role="switch"/)
  assert.match(unavailable, /role="alert"/)
  assert.match(unavailable, /Notification settings are unavailable/)
  assert.match(unavailable, /Try again/)
  assert.doesNotMatch(saved, /Preference saved\./)
  assert.doesNotMatch(saved, /settings-notification-feedback/)
  assert.doesNotMatch(saving, /Saving notification preference/)
  assert.match(saving, /role="switch"[^>]*disabled/)
  assert.match(saving, /aria-busy="true"/)
  assert.doesNotMatch(failed, /The preference could not be saved/)
  assert.match(failed, /role="switch"[^>]*aria-checked="true"/)

  const added = []
  const closed = []
  const mockToast = {
    add(options) {
      added.push(options)
    },
    close(id) {
      closed.push(id)
    },
  }

  notifyNotificationSaveState('saving', mockToast)
  notifyNotificationSaveState('saved', mockToast)
  notifyNotificationSaveState('reconciling', mockToast)
  notifyNotificationSaveState('reconciled', mockToast)
  notifyNotificationSaveState('error', mockToast)
  notifyNotificationSaveState('idle', mockToast)

  assert.deepEqual(
    added.map(({ id, type, title }) => ({ id, type, title })),
    [
      {
        id: notificationToastId,
        type: 'loading',
        title: 'Saving notification preference…',
      },
      {
        id: notificationToastId,
        type: 'success',
        title: 'Preference saved.',
      },
      {
        id: notificationToastId,
        type: 'loading',
        title: 'Checking the saved preference…',
      },
      {
        id: notificationToastId,
        type: 'info',
        title: 'Preference reloaded after an interrupted save.',
      },
      {
        id: notificationToastId,
        type: 'error',
        title: 'Preference could not be saved.',
      },
    ],
  )
  assert.equal(added[1].description, undefined)
  assert.match(added[4].description, /The last saved value remains selected/)
  assert.deepEqual(closed, [notificationToastId])
  assert.match(pageSource, /from '\.\.\/\.\.\/\.\.\/components\/ui\/toast\.jsx'/)
  assert.match(appSource, /import \{ Toaster \} from '\.\/components\/ui\/toast\.jsx'/)
  assert.match(appSource, /<Toaster>/)
})

test('retention cards report results through one replaceable toast each', async () => {
  const { retentionFeedback } = await import(
    '../../../features/superadmin/settings/retentionFeedback.js'
  )
  const calls = []
  const feedback = retentionFeedback({
    add: (toast) => calls.push([toast.id, toast.type, toast.title]),
    close: (id) => calls.push([id, 'closed']),
  }, 'card')
  feedback.success('Saved.')
  feedback.error('Failed.')
  feedback.clear()
  assert.deepEqual(calls, [
    ['card', 'success', 'Saved.'],
    ['card', 'error', 'Failed.'],
    ['card', 'closed'],
  ])
})

test('Notifications preference helpers use the Flask API and reconcile uncertain saves', async () => {
  const calls = []
  const request = async (path, options) => {
    calls.push({ path, options })
    return {
      data: {
        settings_audit_retention_changed: { enabled: options?.method === 'PATCH' ? false : true },
      },
    }
  }

  assert.deepEqual(await getNotificationPreference(request), { enabled: true })
  assert.deepEqual(
    await saveNotificationPreference(false, 'csrf-value', request),
    { enabled: false },
  )
  assert.deepEqual(calls, [
    {
      path: '/api/superadmin/settings/notifications',
      options: { method: 'GET' },
    },
    {
      path: '/api/superadmin/settings/notifications',
      options: {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRF-Token': 'csrf-value',
        },
        body: JSON.stringify({
          event_key: 'settings_audit_retention_changed',
          enabled: false,
        }),
      },
    },
  ])

  assert.equal(shouldReloadNotificationPreference({ status: 403 }), false)
  assert.equal(shouldReloadNotificationPreference({ status: 503 }), true)
  assert.equal(shouldReloadNotificationPreference(new Error('network error')), true)
})

test('Invalid settings hashes fall back to General content', () => {
  const markup = renderSettingsAtHash('#not-a-settings-category')
  const headings = [...markup.matchAll(/<h2[^>]*>([\s\S]*?)<\/h2>/g)]
    .map((match) => match[1])

  assert.deepEqual(headings, ['General'])
})

test('General groups descriptive settings rows in section cards without metadata badges', () => {
  const markup = renderToStaticMarkup(createElement(GeneralSettingsSection, {
    result: {
      state: 'ready',
      data: {
        application_name: { value: 'iCare', source: 'product_identity' },
        application_version: { value: null, source: 'not_configured' },
        environment: { value: 'development', source: 'system_default' },
        system_timezone: { value: 'Taipei Standard Time', source: 'system_default' },
        language: {
          value: 'en',
          display_name: 'English',
          source: 'document_default',
        },
        date_format: { value: null, source: 'not_configured' },
        time_format: { value: null, source: 'not_configured' },
      },
    },
    onRetry() {},
  }))

  assert.match(markup, /<h2[^>]*>General<\/h2>/)
  assert.match(markup, /Application identity and host runtime details\./)
  assert.match(
    markup,
    /Language and display-format defaults reported for this installation\./,
  )
  assert.match(markup, /Application name/)
  assert.match(markup, /Name used to identify the application\./)
  assert.match(markup, /iCare/)
  assert.match(markup, /Application version/)
  assert.match(markup, /development/)
  assert.match(markup, /Environment value reported by the app runtime\./)
  assert.match(markup, /Taipei Standard Time/)
  assert.match(markup, /English/)
  assert.match(markup, /Date format/)
  assert.match(markup, /Time format/)
  assert.equal((markup.match(/Not configured/g) ?? []).length, 3)
  assert.equal((markup.match(/class="settings-section-layout"/g) ?? []).length, 2)
  assert.equal((markup.match(/data-slot="card"/g) ?? []).length, 2)
  assert.equal((markup.match(/data-slot="separator"/g) ?? []).length, 5)
  assert.doesNotMatch(markup, /System default|Product identity/)
  assert.doesNotMatch(markup, /data-slot="badge"/)
  assert.doesNotMatch(markup, /<(?:input|select|form)\b/)
})

test('General announces loading and offers a retry when unavailable', () => {
  const loading = renderToStaticMarkup(createElement(GeneralSettingsSection, {
    result: { state: 'loading', data: null },
    onRetry() {},
  }))
  const unavailable = renderToStaticMarkup(
    createElement(GeneralSettingsSection, {
      result: { state: 'unavailable', data: null },
      onRetry() {},
    }),
  )

  assert.match(loading, /role="status"/)
  assert.match(loading, /Loading General settings/)
  assert.match(unavailable, /role="alert"/)
  assert.match(unavailable, /General settings are unavailable/)
  assert.match(unavailable, /Try again/)
  assert.match(unavailable, /data-slot="button"/)
})

test('Data Management stacks retention, report, overview, and policy sections', () => {
  const markup = renderSettingsAtHash('#data-management')
  const titles = [
    'Audit event retention',
    'Resolved report retention',
    'Retention overview',
    'Policy information',
  ]
  const titlePositions = titles.map((title) =>
    markup.indexOf(`<h3 id="settings-group-${title.toLowerCase().replaceAll(' ', '-')}-title">${title}</h3>`),
  )

  assert.equal((markup.match(/class="settings-section-layout"/g) ?? []).length, 4)
  assert.ok(titlePositions.every((position) => position >= 0))
  assert.deepEqual(
    titlePositions,
    [...titlePositions].sort((first, second) => first - second),
  )
  assert.doesNotMatch(markup, /settings-content__grid/)
  assert.match(markup, /Retention overview/)
  assert.match(markup, /Settings audit events/)
  assert.match(markup, /Session activity<\/dt><dd>30 days<\/dd>/)
  assert.match(markup, /Reduction grace period<\/dt><dd>7 days<\/dd>/)
  assert.match(
    markup,
    /Settings audit events are kept for the active period shown above\./,
  )
  assert.match(markup, /set this period from 180 to 1,095 days/)
  assert.match(markup, /Shorter periods take effect after a seven-day grace period/)
  assert.match(markup, /Events under an active investigation hold are not deleted\./)
  assert.match(markup, /Session activity has a separate 30-day retention period\./)
  assert.match(
    markup,
    /Student records and accounts are not affected by this Settings audit policy\./,
  )
})

test('Settings content uses the shared section layout without nested centering', async () => {
  const styles = await readFile(
    new URL('./SuperAdminSettings.css', import.meta.url),
    'utf8',
  )
  const normalizedStyles = styles.replace(/\s+/g, ' ')

  assert.match(pageSource, /className="settings-content min-w-0"/)
  assert.match(pageSource, /<SettingsSectionLayout/)
  assert.match(
    normalizedStyles,
    /\.settings-layout\s*\{[^}]*gap:\s*var\(--space-6\)/,
  )
  const contentStyles = normalizedStyles.match(/\.settings-content\s*\{([^}]*)\}/)?.[1]
  assert.ok(contentStyles)
  assert.doesNotMatch(contentStyles, /max-width|margin-inline/)
  assert.doesNotMatch(normalizedStyles, /\.settings-content__grid\s*\{/)
})

test('General uses aligned description and card columns that stack when content is narrow', async () => {
  const styles = await readFile(
    new URL('./SuperAdminSettings.css', import.meta.url),
    'utf8',
  )
  const normalizedStyles = styles.replace(/\s+/g, ' ')

  const layoutSource = await readFile(
    new URL('../../../components/superadmin/settings/SettingsSectionLayout.jsx', import.meta.url),
    'utf8',
  )

  assert.match(layoutSource, /function SettingsSectionLayout\(/)
  assert.match(pageSource, /className="settings-section-separator"/)
  assert.match(
    normalizedStyles,
    /\.settings-section-layout\s*\{[^}]*grid-template-columns:\s*minmax\(12rem,\s*0\.4fr\)\s+minmax\(0,\s*1fr\)[^}]*gap:\s*var\(--space-6\)/,
  )
  assert.match(
    normalizedStyles,
    /\.settings-general-field__value\s*\{[^}]*text-align:\s*right;/,
  )
  assert.match(
    normalizedStyles,
    /@container\s+settings-content\s*\(max-width:\s*52rem\)\s*\{\s*\.settings-section-layout\s*\{[^}]*grid-template-columns:\s*minmax\(0,\s*1fr\)/,
  )
})

test('Retention controls use horizontal rows, compact inputs, and a disabled review state', async () => {
  const styles = await readFile(
    new URL('./SuperAdminSettings.css', import.meta.url),
    'utf8',
  )
  const normalizedStyles = styles.replace(/\s+/g, ' ')

  assert.match(pageSource, /disabled=\{isRetentionReviewDisabled\(/)
  assert.match(pageSource, /className="audit-retention-form-row"/)
  assert.match(pageSource, /className="audit-retention-input min-h-11 max-w-48"/)
  assert.match(
    normalizedStyles,
    /\.audit-retention-form-control\s*\{[^}]*justify-content:\s*flex-end;/,
  )
  assert.match(
    normalizedStyles,
    /@container\s+settings-section-card\s*\(max-width:\s*28rem\)[\s\S]*?\.audit-retention-form-row\s*\{[^}]*grid-template-columns:\s*minmax\(0,\s*1fr\)/,
  )
})

test('Settings uses Flask retention APIs and never accesses Supabase in the browser', () => {
  assert.match(pageSource, /requestJson/)
  assert.match(pageSource, /\/api\/superadmin\/settings\/audit-retention/)
  assert.match(pageSource, /\/api\/superadmin\/settings\/general/)
  assert.match(pageSource, /\/preview/)
  assert.doesNotMatch(
    `${pageSource}\n${preferenceSource}`,
    /from ['"][^'"]*(?:supabase|@supabase)|createClient\s*\(/i,
  )
})

test('Settings keeps headings and controls within the project design system', async () => {
  const styles = await readFile(
    new URL('./SuperAdminSettings.css', import.meta.url),
    'utf8',
  ).catch(() => '')
  const normalizedStyles = styles.replace(/\s+/g, ' ')

  assert.match(pageSource, /className="superadmin-settings-page/)
  assert.match(
    normalizedStyles,
    /\.superadmin-settings-page h1\s*\{[^}]*font-size:\s*clamp\([^}]*var\(--font-size-2xl\)/,
  )
  assert.match(
    normalizedStyles,
    /\.superadmin-settings-page h2\s*\{[^}]*font-size:\s*var\(--font-size-lg\)/,
  )
  assert.match(pageSource, /min="180"/)
  assert.match(pageSource, /max="1095"/)
  assert.match(pageSource, /step="1"/)
  assert.match(pageSource, /name="csrf_token"|csrf_token/)
  assert.match(pageSource, /type="password"/)
  assert.match(pageSource, /setPassword\(''\)/)
  assert.match(normalizedStyles, /@media\s*\(max-width:/)
  assert.match(
    normalizedStyles,
    /@media\s*\(max-width:\s*36rem\)\s*\{\s*\.settings-layout\s*\{[^}]*grid-template-columns:\s*minmax\(0,\s*1fr\)/,
  )
  assert.match(
    normalizedStyles,
    /\.audit-retention-actions\s*\{[^}]*flex-direction:\s*column;/,
  )
  assert.match(
    normalizedStyles,
    /\.superadmin-settings-page \[data-slot="button"\]:disabled\s*\{[^}]*cursor:\s*not-allowed;/,
  )
})

test('Notifications uses the visible 44×24px shadcn switch with a 44px touch target', async () => {
  const [styles, switchSource] = await Promise.all([
    readFile(new URL('./SuperAdminSettings.css', import.meta.url), 'utf8'),
    readFile(new URL('../../../components/ui/switch.jsx', import.meta.url), 'utf8'),
  ])
  const normalizedStyles = styles.replace(/\s+/g, ' ')
  const normalizedSwitchSource = switchSource.replace(/\s+/g, ' ')
  const markup = renderToStaticMarkup(createElement(NotificationsSettingsSection, {
    result: { state: 'ready', enabled: true },
    saveState: 'idle',
    onToggle() {},
    onRetry() {},
  }))

  assert.match(markup, /role="switch"/)
  assert.match(markup, /data-size="lg"/)
  assert.match(
    normalizedSwitchSource,
    /data-\[size=lg\]:h-6 data-\[size=lg\]:w-11/,
  )
  assert.match(
    normalizedSwitchSource,
    /group-data-\[size=lg\]\/switch:size-5/,
  )
  assert.match(
    normalizedSwitchSource,
    /group-data-\[size=lg\]\/switch:data-checked:translate-x-\[22px\]/,
  )
  assert.match(
    normalizedSwitchSource,
    /data-checked:bg-primary data-unchecked:bg-slate-400/,
  )
  assert.match(
    normalizedSwitchSource,
    /data-slot="switch-thumb"[^>]*bg-white/,
  )
  assert.match(
    normalizedStyles,
    /\.settings-notification-switch\s*\{[^}]*min-height:\s*24px;/,
  )
  assert.match(
    normalizedStyles,
    /\.settings-notification-switch::after\s*\{[^}]*inset-block:\s*-10px;[^}]*inset-inline:\s*0;/,
  )
  assert.doesNotMatch(
    normalizedStyles,
    /\.settings-notification-switch\[data-unchecked\]/,
  )
})

test('Settings primary actions keep ICARE colors over Bootstrap utilities', async () => {
  const styles = await readFile(
    new URL('./SuperAdminSettings.css', import.meta.url),
    'utf8',
  )
  const normalizedStyles = styles.replace(/\s+/g, ' ')

  assert.match(
    normalizedStyles,
    /\.superadmin-settings-page \[data-slot="button"\]\.audit-retention-primary-action\s*\{[^}]*border-color:\s*var\(--color-primary\)\s*!important;[^}]*background-color:\s*var\(--color-primary\)\s*!important;[^}]*color:\s*var\(--color-canvas\)\s*!important;/,
  )
  assert.match(
    normalizedStyles,
    /\.audit-retention-primary-action:hover:not\(:disabled\)[^{}]*\{[^}]*border-color:\s*var\(--color-primary-hover\)\s*!important;[^}]*background-color:\s*var\(--color-primary-hover\)\s*!important;/,
  )
  assert.match(
    normalizedStyles,
    /\.superadmin-settings-page \[data-slot="button"\]\.audit-retention-primary-action:disabled\s*\{[^}]*border-color:\s*var\(--color-disabled\)\s*!important;[^}]*background-color:\s*var\(--color-disabled\)\s*!important;[^}]*color:\s*var\(--color-disabled-text\)\s*!important;/,
  )
})

test('secondary buttons keep a soft 1px outline that beats the Bootstrap border', async () => {
  const { readFile } = await import('node:fs/promises')
  for (const [file, selector] of [
    ['./SuperAdminSettings.css', '.audit-retention-secondary-action {'],
    ['../../shared/PublicNotice.css', '.public-notice__button {'],
  ]) {
    const css = await readFile(new URL(file, import.meta.url), 'utf8')
    const rule = css.slice(css.indexOf(selector), css.indexOf('}', css.indexOf(selector)))

    assert.match(rule, /border: 1px solid var\(--color-primary-border[^;]*!important;/, file)
    assert.match(rule, /color: var\(--color-primary[^;]*!important;/, file)
  }
})

test('secondary buttons fill navy on hover and the settings page shows one notice link', async () => {
  const { readFile } = await import('node:fs/promises')
  const css = await readFile(new URL('./SuperAdminSettings.css', import.meta.url), 'utf8')
  const start = css.indexOf('.audit-retention-secondary-action:hover')
  const hover = css.slice(start, css.indexOf('}', start))

  assert.match(hover, /background: var\(--color-primary\)/)
  assert.match(hover, /color: var\(--color-canvas\) !important/)
  assert.match(css, /:has\(#settings-group-privacy-notice-title\) \.role-page-footer \{\s*display: none;/)
})

test('System Operations sub-headings are readable', async () => {
  const { readFile } = await import('node:fs/promises')
  const css = await readFile(new URL('./SuperAdminSettings.css', import.meta.url), 'utf8')

  assert.match(css, /\.settings-operations h4 \{\s*font-size: 1\.25rem;/)
})

function renderIntegrations(result) {
  return renderToStaticMarkup(createElement(IntegrationsSettingsView, { result }))
}

test('Integrations announces loading and reports a failed request without statuses', () => {
  const loading = renderSettingsAtHash('#integrations')
  const unavailable = renderIntegrations({ state: 'unavailable', data: null })

  assert.match(loading, /role="status"[^>]*>Checking integration status/)
  assert.doesNotMatch(loading, /Healthy|Not configured/)
  assert.match(unavailable, /role="alert"/)
  assert.match(unavailable, /Integration status is unavailable/)
  assert.doesNotMatch(unavailable, /data-slot="badge"/)
})

test('Integrations shows two read-only status rows with text badges', () => {
  for (const [supabase, redis, labels] of [
    ['healthy', 'unavailable', ['Healthy', 'Unavailable']],
    ['not_configured', 'healthy', ['Not configured', 'Healthy']],
  ]) {
    const markup = renderIntegrations({
      state: 'ready',
      data: { supabase: { status: supabase }, redis: { status: redis } },
    })

    assert.deepEqual(
      [...markup.matchAll(/<dt>([^<]+)<\/dt>/g)].map((match) => match[1]),
      ['Supabase Auth', 'Redis'],
    )
    assert.deepEqual(
      [...markup.matchAll(/data-slot="badge"[^>]*>([^<]+)</g)]
        .map((match) => match[1]),
      labels,
    )
    assert.doesNotMatch(markup, /<(?:a|button|input|select|form)\b/)
  }
})

test('Integrations accepts only the exact status contract', () => {
  const healthy = { status: 'healthy' }

  assert.equal(isIntegrationStatuses({ supabase: healthy, redis: healthy }), true)
  for (const value of [
    undefined,
    null,
    { supabase: healthy },
    { supabase: healthy, redis: healthy, extra: healthy },
    { supabase: healthy, redis: { status: 'degraded' } },
    { supabase: healthy, redis: { status: 'toString' } },
    { supabase: healthy, redis: { status: 'healthy', url: 'redis://x' } },
  ]) {
    assert.equal(isIntegrationStatuses(value), false, JSON.stringify(value))
  }
})

test('Integrations reads only the Flask API, once per visit', () => {
  assert.match(integrationsSource, /'\/api\/superadmin\/settings\/integrations'/)
  assert.match(integrationsSource, /controller\.abort\(\)/)
  assert.doesNotMatch(
    integrationsSource,
    /setInterval|setTimeout|@supabase|createClient|auth\/v1/,
  )
})

test('Report retention loads in place and keeps fixed periods read-only', () => {
  const markup = renderSettingsAtHash('#data-management')

  assert.match(markup, /Loading report retention policy/)
  assert.match(markup, /Resolved Student\/Parent reports<\/dt><dd>180 days<\/dd>/)
  assert.match(markup, /Super Admin messages<\/dt><dd>365 days<\/dd>/)
  assert.match(markup, /Student\/Parent reports stay at 180 days\./)
})

test('Report retention accepts only the approved range and exact contracts', () => {
  const {
    describeRetentionImpact,
    isHelpFeedbackRetentionPolicy,
    isHelpFeedbackRetentionPreview,
    parseHelpFeedbackRetentionDays,
  } = retentionHelpers

  for (const [text, days] of [
    ['90', 90], ['365', 365], ['89', null], ['366', null], ['90.5', null], ['', null],
  ]) {
    assert.equal(parseHelpFeedbackRetentionDays(text), days, text)
  }
  const policy = {
    active_days: 180, pending_days: null, pending_effective_at: null, revision: 0,
  }
  assert.equal(isHelpFeedbackRetentionPolicy(policy), true)
  assert.equal(isHelpFeedbackRetentionPolicy({ ...policy, pending_days: 90 }), false)
  const preview = {
    requested_days: 90,
    revision: 0,
    affected_count: 1,
    effective_at: '2026-12-11T00:00:00+00:00',
    preview_receipt: 'signed',
  }
  assert.equal(isHelpFeedbackRetentionPreview(preview, 90, 0), true)
  assert.equal(isHelpFeedbackRetentionPreview(preview, 90, 1), false)
  assert.match(describeRetentionImpact(preview), /^1 resolved Admin or Teacher report /)
})
