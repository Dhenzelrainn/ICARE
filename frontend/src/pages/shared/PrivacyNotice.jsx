import { useEffect, useState } from 'react'
import { Button } from '../../components/ui/button.jsx'
import { PrivacyNoticeText } from '../../components/shared/PrivacyNoticeText.jsx'
import { formatPublishedAt, isPublication, publicReadFailure } from '../../features/shared/privacyNotice.js'
import { requestJson } from '../../lib/api.js'
import './PublicNotice.css'

const publicPath = '/api/public/privacy-notice'

export default function PrivacyNotice({ initialResult }) {
  const [attempt, setAttempt] = useState(0)
  const [result, setResult] = useState(initialResult ?? { state: 'loading' })

  useEffect(() => {
    const controller = new AbortController()
    requestJson(publicPath, { signal: controller.signal })
      .then((response) => {
        if (!isPublication(response?.data)) {
          throw new Error('The Privacy Notice response is invalid.')
        }
        setResult({ state: 'ready', data: response.data })
      })
      .catch((error) => {
        if (!controller.signal.aborted) setResult({ state: publicReadFailure(error) })
      })
    return () => controller.abort()
  }, [attempt])

  return (
    <main className="public-notice">
      <img src="/static/icare_logo2.png" alt="ICARE" className="public-notice__logo" />
      <article className="public-notice__card" aria-labelledby="privacy-notice-heading">
        <h1 id="privacy-notice-heading">Privacy Notice</h1>
        {result.state === 'loading' && (
          <p role="status" aria-busy="true">Loading the Privacy Notice…</p>
        )}
        {result.state === 'ready' && (
          <>
            <p className="public-notice__meta">
              Version {result.data.version}, published {formatPublishedAt(result.data.published_at)}
            </p>
            <PrivacyNoticeText body={result.data.body} />
          </>
        )}
        {result.state === 'unpublished' && <p>The Privacy Notice has not been published yet.</p>}
        {result.state === 'unavailable' && (
          <p role="alert">The Privacy Notice could not be loaded right now.</p>
        )}
        <div className="public-notice__actions">
          {result.state === 'unavailable' && (
            <Button
              type="button"
              variant="outline"
              className="public-notice__button"
              onClick={() => {
                setResult({ state: 'loading' })
                setAttempt((value) => value + 1)
              }}
            >
              Try again
            </Button>
          )}
          <a className="public-notice__link" href="/">Return to ICARE</a>
        </div>
      </article>
    </main>
  )
}
