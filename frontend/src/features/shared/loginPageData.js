export function readLoginPageData(documentRef = document) {
  const csrfToken =
    documentRef.querySelector('meta[name="csrf-token"]')?.content ?? ''
  const messagesElement = documentRef.getElementById('icare-login-messages')
  let messages = []

  if (messagesElement) {
    try {
      const parsedMessages = JSON.parse(messagesElement.textContent)
      if (Array.isArray(parsedMessages)) {
        messages = parsedMessages.filter(
          (entry) =>
            Array.isArray(entry) &&
            typeof entry[0] === 'string' &&
            typeof entry[1] === 'string',
        )
      }
    } catch {
      messages = []
    }
  }

  return { csrfToken, messages }
}
