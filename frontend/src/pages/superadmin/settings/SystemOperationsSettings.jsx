import { SettingsSectionLayout } from '../../../components/superadmin/settings/SettingsSectionLayout.jsx'
import { MaintenanceModeSettings } from './MaintenanceModeSettings.jsx'
import { PrivacyNoticeSettings } from './PrivacyNoticeSettings.jsx'

export function SystemOperationsSettingsSection() {
  return (
    <section
      className="settings-content__section"
      id="system-operations"
      aria-labelledby="system-operations-title"
    >
      <header className="settings-content__heading">
        <h2 id="system-operations-title">System Operations</h2>
        <p>Maintenance windows and the public Privacy Notice.</p>
      </header>
      <div className="settings-section-groups">
        <SettingsSectionLayout
          id="maintenance-mode"
          title="Maintenance mode"
          description="Block Admin, Teacher, Student, and learning-game access for a set time. Super Admins and the Privacy Notice stay available."
        >
          <MaintenanceModeSettings />
        </SettingsSectionLayout>
        <SettingsSectionLayout
          id="privacy-notice"
          title="Privacy Notice"
          description={(
            <>
              Draft, preview, and publish the notice that visitors and every portal can read.
              {/* New tab: leaving this page would discard unsaved notice text. */}
              <a className="settings-notice-link" href="/privacy-notice" target="_blank" rel="noopener">
                Privacy Notice
              </a>
            </>
          )}
        >
          <PrivacyNoticeSettings />
        </SettingsSectionLayout>
      </div>
    </section>
  )
}
