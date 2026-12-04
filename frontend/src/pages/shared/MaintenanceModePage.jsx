import { Button } from '../../components/ui/button.jsx'
import './PublicNotice.css'

const readCsrfToken = () => (typeof document === 'undefined'
  ? ''
  : document.querySelector('meta[name="csrf-token"]')?.content ?? '')

export default function MaintenanceModePage({
  endsAt,
  signedIn,
  csrfToken = readCsrfToken(),
}) {
  return (
    <main className="public-notice">
      <img src="/static/icare_logo2.png" alt="ICARE" className="public-notice__logo" />
      <section className="public-notice__card" aria-labelledby="maintenance-heading">
        <h1 id="maintenance-heading">ICARE is under maintenance</h1>
        <p>Portals and learning games are unavailable for now. Nothing was saved from your last request.</p>
        {endsAt && <p><strong>Expected to end:</strong> {endsAt}</p>}
        <div className="public-notice__actions">
          <a className="public-notice__link" href="/privacy-notice">Privacy Notice</a>
          {signedIn && (
            <form action="/logout" method="post">
              <input type="hidden" name="csrf_token" value={csrfToken} />
              <Button type="submit" variant="outline" className="public-notice__button">
                Sign out
              </Button>
            </form>
          )}
        </div>
      </section>
    </main>
  )
}
