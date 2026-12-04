import './PrivacyNoticeText.css'

// The one presentation of notice text, shared by preview, history, and public page.
export function PrivacyNoticeText({ body }) {
  return <div className="privacy-notice-text">{body}</div>
}
