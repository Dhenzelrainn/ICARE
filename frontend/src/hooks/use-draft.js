import { useEffect, useState } from 'react'
import { readDraft, writeDraft } from '../features/shared/enrollmentDraft.js'

// useState that survives a reload of the tab.
export function useDraft(name, initial) {
  const [value, setValue] = useState(() => readDraft(name, typeof initial === 'function' ? initial() : initial))
  useEffect(() => writeDraft(name, value), [name, value])
  return [value, setValue]
}
