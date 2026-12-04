import { requestJson } from '../../../lib/api.js'

const notificationPreferencePath = '/api/superadmin/settings/notifications'
const notificationEventKey = 'settings_audit_retention_changed'

function parseNotificationPreference(response) {
  const data = response?.data
  const eventPreference = data?.[notificationEventKey]

  if (
    !data
    || typeof data !== 'object'
    || Array.isArray(data)
    || Object.keys(data).length !== 1
    || !eventPreference
    || typeof eventPreference !== 'object'
    || Array.isArray(eventPreference)
    || Object.keys(eventPreference).length !== 1
    || typeof eventPreference.enabled !== 'boolean'
  ) {
    throw new Error('The notification preference response is invalid.')
  }

  return { enabled: eventPreference.enabled }
}

export async function getNotificationPreference(
  sendRequest = requestJson,
  options = {},
) {
  const response = await sendRequest(notificationPreferencePath, {
    method: 'GET',
    ...options,
  })
  return parseNotificationPreference(response)
}

export async function saveNotificationPreference(
  enabled,
  csrfToken,
  sendRequest = requestJson,
) {
  if (typeof enabled !== 'boolean' || typeof csrfToken !== 'string' || !csrfToken) {
    throw new Error('The notification preference request is invalid.')
  }

  const response = await sendRequest(notificationPreferencePath, {
    method: 'PATCH',
    headers: {
      'Content-Type': 'application/json',
      'X-CSRF-Token': csrfToken,
    },
    body: JSON.stringify({
      event_key: notificationEventKey,
      enabled,
    }),
  })
  return parseNotificationPreference(response)
}

export function shouldReloadNotificationPreference(error) {
  const status = error?.status
  return !Number.isInteger(status) || status < 400 || status >= 500
}

export const notificationToastId = 'settings-notification-preference'

const notificationToastPayloads = {
  saving: {
    type: 'loading',
    title: 'Saving notification preference…',
    description: undefined,
    timeout: 0,
  },
  saved: {
    type: 'success',
    title: 'Preference saved.',
    description: undefined,
    priority: 'low',
    timeout: 5000,
  },
  reconciling: {
    type: 'loading',
    title: 'Checking the saved preference…',
    description: undefined,
    timeout: 0,
  },
  reconciled: {
    type: 'info',
    title: 'Preference reloaded after an interrupted save.',
    description: undefined,
    priority: 'low',
    timeout: 5000,
  },
  error: {
    type: 'error',
    title: 'Preference could not be saved.',
    description: 'The last saved value remains selected. Try again.',
    priority: 'high',
    timeout: 6000,
  },
}

export function notifyNotificationSaveState(saveState, toastManager) {
  if (!toastManager) return

  if (saveState === 'idle') {
    toastManager.close?.(notificationToastId)
    return
  }

  const payload = notificationToastPayloads[saveState]
  if (!payload) return

  toastManager.add?.({
    id: notificationToastId,
    ...payload,
  })
}
