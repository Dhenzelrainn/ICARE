import { useState } from 'react'
import { Input } from '../../components/ui/input.jsx'
import {
  ACCEPTED_FILES, canAddFile, documentStatus, documentUrl, fileProblem, sendFile,
} from '../../features/shared/enrollmentDocuments.js'

// The documents of one saved application. A chosen file is sent right away.
export default function DocumentUploads({ initial, assisted, failed = {} }) {
  const [documents, setDocuments] = useState(initial)
  const [errors, setErrors] = useState(failed)
  const [busy, setBusy] = useState('')

  async function send(code, input) {
    const file = input.files[0]
    input.value = ''
    if (!file) return
    let error = fileProblem(file)
    if (!error) {
      setBusy(code)
      setErrors((current) => ({ ...current, [code]: '' }))
      try {
        const { data } = await sendFile(documentUrl(assisted), code, file)
        setDocuments(data.documents)
      } catch (failure) {
        error = failure.status ? failure.message : 'The file was not sent. Try again.'
      }
      setBusy('')
    }
    setErrors((current) => ({ ...current, [code]: error }))
  }

  return (
    <ul className="enrollment-documents">
      {documents.map((item) => (
        <li key={item.code}>
          <label htmlFor={`document-${item.code}`}>{item.label}</label>
          <p role="status">{busy === item.code ? 'Sending the file…' : documentStatus(item)}</p>
          {canAddFile(item) && (
            <Input
              id={`document-${item.code}`}
              type="file"
              accept={ACCEPTED_FILES}
              disabled={Boolean(busy)}
              aria-invalid={errors[item.code] ? true : undefined}
              onChange={(event) => send(item.code, event.target)}
            />
          )}
          {errors[item.code] && <p className="enrollment__error" role="alert">{errors[item.code]}</p>}
        </li>
      ))}
    </ul>
  )
}
