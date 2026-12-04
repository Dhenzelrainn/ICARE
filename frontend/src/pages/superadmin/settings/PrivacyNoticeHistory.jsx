import { useState } from 'react'
import { Button } from '../../../components/ui/button.jsx'
import { PrivacyNoticeText } from '../../../components/shared/PrivacyNoticeText.jsx'
import { formatPublishedAt, isPublication, isVersionPage } from '../../../features/shared/privacyNotice.js'
import { requestJson } from '../../../lib/api.js'

const secondary = 'audit-retention-secondary-action min-h-11 cursor-pointer'

// Read-only: published versions can be opened, never changed.
export function PrivacyNoticeHistory({ path }) {
  const [page, setPage] = useState(null)
  const [selected, setSelected] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function load(url, valid, apply) {
    setBusy(true)
    setError('')
    try {
      const response = await requestJson(url)
      if (!valid(response?.data)) throw new Error('The history response is invalid.')
      apply(response.data)
    } catch {
      setError('Version history could not be loaded. Try again.')
    } finally {
      setBusy(false)
    }
  }

  const loadPage = (cursor) => load(
    cursor ? `${path}/versions?cursor=${cursor}` : `${path}/versions`,
    isVersionPage,
    (data) => setPage({
      versions: cursor ? [...page.versions, ...data.versions] : data.versions,
      next_cursor: data.next_cursor,
    }),
  )
  const open = (version) => load(`${path}/versions/${version}`, isPublication, setSelected)

  return (
    <div className="privacy-notice-history">
      <h4 className="m-0">Version history</h4>
      {error && (
        <p className="audit-retention-notice audit-retention-notice--error" role="alert">{error}</p>
      )}
      {!page && (
        <Button type="button" variant="outline" className={secondary} disabled={busy} onClick={() => loadPage()}>
          {busy ? 'Loading…' : 'Show version history'}
        </Button>
      )}
      {page && page.versions.length === 0 && <p className="m-0">No version has been published yet.</p>}
      {page && page.versions.length > 0 && (
        <ul className="privacy-notice-history__list">
          {page.versions.map((row) => (
            <li key={row.version}>
              <span>Version {row.version}, {formatPublishedAt(row.published_at)}</span>
              <Button
                type="button"
                variant="outline"
                className={secondary}
                disabled={busy}
                aria-label={`View version ${row.version}`}
                onClick={() => open(row.version)}
              >
                View
              </Button>
            </li>
          ))}
        </ul>
      )}
      {page?.next_cursor && (
        <Button type="button" variant="outline" className={secondary} disabled={busy} onClick={() => loadPage(page.next_cursor)}>
          Load older versions
        </Button>
      )}
      {selected && (
        <section className="privacy-notice-preview" aria-label={`Version ${selected.version}`}>
          <strong>Version {selected.version}</strong>
          <PrivacyNoticeText body={selected.body} />
          <Button type="button" className="audit-retention-primary-action min-h-11 cursor-pointer" onClick={() => setSelected(null)}>
            Close version
          </Button>
        </section>
      )}
    </div>
  )
}
