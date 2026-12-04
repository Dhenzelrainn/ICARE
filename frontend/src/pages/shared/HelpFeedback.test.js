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
  '../../..',
)
const viteServer = await createServer({
  root: frontendRoot,
  configFile: path.join(frontendRoot, 'vite.config.js'),
  logLevel: 'silent',
  server: { middlewareMode: true },
})
const { default: HelpFeedback, ReportCollection } = await viteServer.ssrLoadModule(
  '/src/pages/shared/HelpFeedback.jsx',
)
const helpFeedbackSource = await readFile(
  new URL('./HelpFeedback.jsx', import.meta.url),
  'utf8',
)
const helpFeedbackStyles = await readFile(
  new URL('./HelpFeedback.css', import.meta.url),
  'utf8',
)

function renderReportCollection(overrides = {}) {
  const element = ReportCollection({
    result: { state: 'ready', reports: [], nextCursor: null },
    isSuperAdmin: true,
    statusFilter: '',
    loadingMore: false,
    paginationError: '',
    isUpdatingStatus: null,
    onLoadMore: () => {},
    onRetry: () => {},
    onStatusSubmit: () => {},
    ...overrides,
  })

  return { element, markup: renderToStaticMarkup(element) }
}

test.after(async () => viteServer.close())

test('submitter page renders the report form, privacy reminder, and loading history', () => {
  const markup = renderToStaticMarkup(
    createElement(HelpFeedback, { role: 'student' }),
  )

  assert.match(markup, /<h1[^>]*>Help &amp; Feedback<\/h1>/)
  assert.match(markup, /<label[^>]*>Category/)
  assert.match(markup, /<label[^>]*>Title/)
  assert.match(markup, /<label[^>]*>Description/)
  assert.match(markup, /Bug/)
  assert.match(markup, /UI\/UX issue/)
  assert.match(markup, /Feature request/)
  assert.match(markup, /Please do not include a child&#x27;s full name or private information/)
  assert.match(markup, /role="status"[^>]*>Loading your reports\./)
  assert.match(markup, /<input(?=[^>]*name="title")(?=[^>]*required="")(?=[^>]*minLength="1")(?=[^>]*maxLength="160")/)
  assert.match(markup, /<textarea(?=[^>]*name="description")(?=[^>]*required="")(?=[^>]*minLength="1")(?=[^>]*maxLength="4000")/)
})

test('Super Admin sees a status-filtered inbox without the report form', () => {
  const markup = renderToStaticMarkup(
    createElement(HelpFeedback, { role: 'superadmin' }),
  )

  assert.match(markup, /<h1[^>]*>Help &amp; Feedback<\/h1>/)
  assert.match(markup, /All statuses/)
  assert.match(markup, /Loading reports\./)
  assert.doesNotMatch(markup, /Submit report/)
  assert.doesNotMatch(markup, /name="description"/)
})

test('Super Admin status filter uses the shared accessible Select menu', () => {
  const markup = renderToStaticMarkup(
    createElement(HelpFeedback, { role: 'superadmin' }),
  )

  assert.match(markup, /data-slot="select-trigger"/)
  assert.match(markup, /aria-label="Filter by status"/)
  assert.match(helpFeedbackSource, /SelectItem value="all">All statuses<\/SelectItem>/)
})

test('page mutations use URL-encoded same-origin API requests with CSRF', () => {
  assert.match(helpFeedbackSource, /const reportsPath = '\/api\/help-feedback\/reports'/)
  assert.match(helpFeedbackSource, /requestJson\(reportsPath,\s*\{/)
  assert.match(helpFeedbackSource, /new URLSearchParams/)
  assert.match(helpFeedbackSource, /application\/x-www-form-urlencoded/)
  assert.match(helpFeedbackSource, /csrf_token/)
  assert.match(
    helpFeedbackSource,
    /\/api\/superadmin\/help-feedback\/reports\/\$\{reportId\}\/status/,
  )
  assert.doesNotMatch(helpFeedbackSource, /dangerouslySetInnerHTML/)
})

test('Super Admin filtered empty state explains there are no matches and suggests a reset', () => {
  const { markup } = renderReportCollection({
    statusFilter: 'in_review',
  })

  assert.match(markup, /No reports match this status/)
  assert.match(markup, /Try All statuses or choose another status\./)
  assert.doesNotMatch(
    markup,
    /Reports will appear here when someone submits one\./,
  )
})

test('unfiltered Super Admin empty state explains that the inbox has no reports yet', () => {
  const { markup } = renderReportCollection()

  assert.match(markup, /No reports have been submitted yet/)
  assert.match(markup, /Reports will appear here when someone submits one\./)
})

test('report load errors offer a retry that returns the current inbox to loading', () => {
  const onRetry = () => {}
  const { element, markup } = renderReportCollection({
    result: { state: 'error', reports: [], nextCursor: null },
    onRetry,
  })
  const retryButton = element.props.children.find(
    (child) => child.props?.onClick === onRetry,
  )

  assert.match(markup, /role="alert"[^>]*>Reports are unavailable right now\./)
  assert.match(markup, />Try again<\/button>/)
  assert.ok(retryButton)
  assert.equal(retryButton.props.type, 'button')
  assert.ok(helpFeedbackSource.includes('onRetry={retryReports}'))

  const retryHandler = helpFeedbackSource.match(
    /function retryReports\(\) \{([\s\S]*?)\n\s{2}\}/,
  )
  assert.ok(retryHandler, 'the page should define a report retry handler')
  assert.ok(retryHandler[1].includes("state: 'loading'"))
  assert.ok(retryHandler[1].includes('setRefreshKey'))
})

test('page styles keep the form and report list responsive and keyboard-visible', () => {
  assert.match(
    helpFeedbackStyles,
    /\.help-feedback-page\s*\{[^}]*min-width:\s*0;[^}]*width:\s*min\(100%,\s*75rem\)/,
  )
  assert.match(helpFeedbackStyles, /@media\s*\(max-width:\s*48rem\)/)
  assert.match(helpFeedbackStyles, /:focus-visible/)
  assert.match(helpFeedbackStyles, /min-height:\s*44px/)
})
