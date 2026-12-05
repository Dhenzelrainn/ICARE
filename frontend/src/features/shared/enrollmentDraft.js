// A half-finished application survives a reload. sessionStorage on purpose: it holds
// child and health details, so it must end when the tab is closed.
const PREFIX = 'icare-enrollment:'

export function readDraft(name, fallback) {
  try {
    const saved = globalThis.sessionStorage.getItem(PREFIX + name)
    return saved === null ? fallback : JSON.parse(saved)
  } catch {
    return fallback
  }
}

export function writeDraft(name, value) {
  try {
    globalThis.sessionStorage.setItem(PREFIX + name, JSON.stringify(value))
  } catch {
    // Storage is blocked or full: the form still works, it just forgets on reload.
  }
}

export function clearDraft() {
  try {
    const storage = globalThis.sessionStorage
    Object.keys(storage)
      .filter((key) => key.startsWith(PREFIX))
      .forEach((key) => storage.removeItem(key))
  } catch {
    // Nothing was saved if storage is blocked.
  }
}

// False when the draft belonged to another school year and was dropped. A new Privacy
// Notice keeps the answers; consent is asked again.
export function keepDraft(stamp) {
  const saved = readDraft('stamp', null)
  // Older stamps also held the notice version, after a colon.
  const same = saved === null || String(saved).split(':')[0] === stamp
  if (!same) clearDraft()
  writeDraft('stamp', stamp)
  return same
}
