import { useEffect, useState } from 'react'
import { isAdminProfilePayload } from '../../../features/admin/profile/adminProfile.js'
import { requestJson } from '../../../lib/api.js'

export function AdminProfileView({ state, profile }) {
  return (
    <section aria-labelledby="admin-profile-title">
      <header className="page-header portal-page-heading">
        <h1 id="admin-profile-title">My profile</h1>
        <p>Account details currently available for your profile.</p>
      </header>

      {state === 'loading' && (
        <p className="role-page-loading" role="status" aria-busy="true">
          Loading Admin profile.
        </p>
      )}

      {state === 'error' && (
        <section
          className="empty-state surface"
          role="alert"
          aria-labelledby="admin-profile-error-title"
        >
          <h2 id="admin-profile-error-title">Profile unavailable</h2>
          <p>Account details could not be loaded. Refresh the page to try again.</p>
        </section>
      )}

      {state === 'loaded' && profile && (
        <section
          className="surface admin-profile-card"
          aria-labelledby="admin-profile-details-title"
        >
          <h2 id="admin-profile-details-title">Account details</h2>
          <dl className="profile-details">
            <div>
              <dt>Username</dt>
              <dd>{profile.username}</dd>
            </div>
            <div>
              <dt>Role</dt>
              <dd>{profile.role}</dd>
            </div>
            <div>
              <dt>Account status</dt>
              <dd>{profile.status}</dd>
            </div>
          </dl>
        </section>
      )}
    </section>
  )
}

export default function AdminProfile() {
  const [result, setResult] = useState({ state: 'loading', profile: null })

  useEffect(() => {
    const controller = new AbortController()

    requestJson('/api/admin/profile', { signal: controller.signal })
      .then((payload) => {
        if (!isAdminProfilePayload(payload)) {
          throw new Error('Admin profile is unavailable.')
        }
        setResult({ state: 'loaded', profile: payload.data })
      })
      .catch(() => {
        if (controller.signal.aborted) return
        setResult({ state: 'error', profile: null })
      })

    return () => controller.abort()
  }, [])

  return <AdminProfileView {...result} />
}
