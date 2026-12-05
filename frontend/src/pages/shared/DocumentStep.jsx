import { useState } from 'react'
import { Input } from '../../components/ui/input.jsx'
import { ACCEPTED_FILES, fileProblem, MAX_FILES } from '../../features/shared/enrollmentDocuments.js'

// Files are only chosen here. They are sent after the application is saved.
export default function DocumentStep({ documents, files, onChange }) {
  const [errors, setErrors] = useState({})

  if (documents.length === 0) return <p>No documents are needed for this school year.</p>

  function choose(code, input) {
    const chosen = [...input.files]
    const error = chosen.length > MAX_FILES
      ? `Choose up to ${MAX_FILES} files.`
      : chosen.map(fileProblem).find(Boolean) ?? ''
    if (error) input.value = ''
    setErrors((current) => ({ ...current, [code]: error }))
    onChange({ ...files, [code]: error ? [] : chosen })
  }

  return (
    <>
      <p>
        Add what you have now: PDF, JPG or PNG, 5 MB each, up to {MAX_FILES} per document.
        Anything left empty is marked “To follow” and can be sent later. Chosen files are
        forgotten if this page is reloaded.
      </p>
      <ul className="enrollment-documents">
        {documents.map(({ code, label }) => {
          const names = (files[code] ?? []).map((file) => file.name).join(', ')
          return (
            <li key={code}>
              <label htmlFor={`document-${code}`}>{label}</label>
              <p role="status">{names ? `Chosen: ${names}` : 'To follow'}</p>
              <Input
                id={`document-${code}`}
                type="file"
                multiple
                accept={ACCEPTED_FILES}
                aria-invalid={errors[code] ? true : undefined}
                onChange={(event) => choose(code, event.target)}
              />
              {errors[code] && <p className="enrollment__error" role="alert">{errors[code]}</p>}
            </li>
          )
        })}
      </ul>
    </>
  )
}
