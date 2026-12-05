import { useEffect, useState } from 'react'
import {
  buildAdminStudentsUrl,
  isAdminStudentPayload,
  isAdminStudentsPayload,
} from '../../../features/admin/students/adminStudents.js'
import { requestJson } from '../../../lib/api.js'
import {
  StudentDetailView,
  StudentDirectoryView,
} from '../../../components/admin/students/AdminStudentRecords.jsx'
import '../../../components/admin/students/StudentTabs.css'
import './AdminStudents.css'

function readSearchParameter() {
  return new URLSearchParams(window.location.search).get('search')?.trim() ?? ''
}

function AdminStudentDirectory() {
  const [searchInput, setSearchInput] = useState(readSearchParameter)
  const [appliedSearch, setAppliedSearch] = useState(readSearchParameter)
  const [result, setResult] = useState({
    state: 'loading',
    records: [],
  })

  useEffect(() => {
    const controller = new AbortController()
    const requestUrl = buildAdminStudentsUrl(appliedSearch)

    requestJson(requestUrl, { signal: controller.signal })
      .then((payload) => {
        if (!isAdminStudentsPayload(payload, appliedSearch)) {
          throw new Error('Student records are unavailable.')
        }
        setResult({ state: 'loaded', records: payload.data })
      })
      .catch(() => {
        if (controller.signal.aborted) return
        setResult({ state: 'error', records: [] })
      })

    return () => controller.abort()
  }, [appliedSearch])

  useEffect(() => {
    function syncSearch() {
      const search = readSearchParameter()
      setSearchInput(search)
      if (search === appliedSearch) return
      setAppliedSearch(search)
      setResult({ state: 'loading', records: [] })
    }

    window.addEventListener('popstate', syncSearch)
    return () => window.removeEventListener('popstate', syncSearch)
  }, [appliedSearch])

  function applySearch(event) {
    event.preventDefault()
    runSearch(searchInput.trim())
  }

  function runSearch(search) {
    setSearchInput(search)
    if (search === appliedSearch) return

    const url = new URL(window.location.href)

    if (search) url.searchParams.set('search', search)
    else url.searchParams.delete('search')

    window.history.pushState(null, '', `${url.pathname}${url.search}${url.hash}`)
    setAppliedSearch(search)
    setResult({ state: 'loading', records: [] })
  }

  return (
    <StudentDirectoryView
      {...result}
      search={appliedSearch}
      searchInput={searchInput}
      onSearchInput={setSearchInput}
      onSearchSubmit={applySearch}
      onSearchClear={() => runSearch('')}
    />
  )
}

function AdminStudentDetail({ studentId }) {
  const [result, setResult] = useState({ state: 'loading', student: null })

  useEffect(() => {
    const controller = new AbortController()
    const requestUrl = `/api/admin/students/${encodeURIComponent(studentId)}`

    requestJson(requestUrl, { signal: controller.signal })
      .then((payload) => {
        if (!isAdminStudentPayload(payload)) {
          throw new Error('Student details are unavailable.')
        }
        setResult({ state: 'loaded', student: payload.data })
      })
      .catch((error) => {
        if (controller.signal.aborted) return
        setResult({
          state: error.status === 404 ? 'notFound' : 'error',
          student: null,
        })
      })

    return () => controller.abort()
  }, [studentId])

  return <StudentDetailView {...result} />
}

export default function AdminStudents({ route }) {
  if (route.page === 'adminStudentDetail') {
    return <AdminStudentDetail studentId={route.studentId} />
  }

  return <AdminStudentDirectory />
}
