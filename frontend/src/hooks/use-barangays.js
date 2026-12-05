import { useEffect, useState } from 'react'
import { requestJson } from '../lib/api.js'

// Pila's barangays from the server, used by the dropdown and by validation.
export function useBarangays() {
  const [list, setList] = useState({ items: [] })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    requestJson('/api/public/enrollment/barangays', { signal: controller.signal })
      .then(({ data }) => setList({ items: data }))
      .catch(() => {
        if (!controller.signal.aborted) setList({ items: [], failed: true })
      })
    return () => controller.abort()
  }, [attempt])

  const retry = () => {
    setList({ items: [] })
    setAttempt((current) => current + 1)
  }

  return { ...list, retry }
}
