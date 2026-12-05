import { useCallback, useEffect, useRef, useState } from 'react'
import { Search, UserRoundPlus, UsersRound, X } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import {
  Pagination,
  PaginationContent,
  PaginationItem,
  PaginationNext,
  PaginationPrevious,
} from '@/components/ui/pagination'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import AdminRegistration from './AdminRegistration.jsx'
import { requestJson } from '../../../lib/api.js'
import {
  filterAdminAccounts,
  loadAllAdminAccounts,
  paginateAdminAccounts,
} from '../../../features/superadmin/accounts/adminAccounts.js'

function readRouteFilters() {
  const parameters = new URLSearchParams(window.location.search)
  const rawPage = Number(parameters.get('page'))
  const rawStatus = parameters.get('status')
  return {
    search: (parameters.get('search') ?? '').trim(),
    page: Number.isSafeInteger(rawPage) && rawPage > 0 ? rawPage : 1,
    status: ['active', 'inactive'].includes(rawStatus) ? rawStatus : 'all',
  }
}

function formatCreatedAt(value) {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value

  return new Intl.DateTimeFormat(undefined, {
    year: 'numeric',
    month: 'long',
    day: 'numeric',
  }).format(date)
}

function AdminAccountsBreadcrumb() {
  return (
    <nav className="dashboard-breadcrumb" aria-label="Breadcrumb">
      <ol>
        <li><span>Super Admin</span></li>
        <li aria-current="page"><span>Admins</span></li>
      </ol>
    </nav>
  )
}

function AdminAccountsTable({
  rows,
  page,
  search,
  status,
  onClearSearch,
  onRegister,
}) {
  const scrollRegionRef = useRef(null)

  function handleScrollKeys(event) {
    const scrollRegion = scrollRegionRef.current
    const increments = {
      ArrowLeft: -80,
      ArrowRight: 80,
    }

    if (event.key === 'Home') {
      scrollRegion.scrollLeft = 0
    } else if (event.key === 'End') {
      scrollRegion.scrollLeft = scrollRegion.scrollWidth
    } else if (Object.hasOwn(increments, event.key)) {
      scrollRegion.scrollLeft += increments[event.key]
    } else {
      return
    }

    event.preventDefault()
  }

  let emptyHeading = 'No admin accounts yet'
  let emptyMessage = 'Registered admin accounts will appear here.'
  if (page > 1) {
    emptyHeading = 'No admin accounts on this page'
    emptyMessage = 'There are no accounts to show on this page.'
  } else if (search || status !== 'all') {
    emptyHeading = 'No matching admin accounts'
    if (search && status !== 'all') {
      emptyMessage = `No ${status} admin accounts match this username. Try a different search or status.`
    } else if (search) {
      emptyMessage = 'No admin accounts match this username. Try a different search.'
    } else {
      emptyMessage = `No ${status} admin accounts are available.`
    }
  }

  return (
    <section className="admin-accounts-results" aria-label="Admin account results">
      <p className="admin-accounts-scroll-hint">
        If the table extends beyond the available width, scroll horizontally. On a
        keyboard, focus the table and use the left and right arrow keys.
      </p>
      <div
        ref={scrollRegionRef}
        className="admin-accounts-table-region"
        role="region"
        tabIndex={0}
        aria-label="Admin accounts table. Use the left and right arrow keys to scroll horizontally."
        onKeyDown={handleScrollKeys}
      >
        <table
          className={`table align-middle admin-accounts-table${rows.length ? '' : ' admin-accounts-table--empty'}`}
        >
          <caption className="visually-hidden">
            Admin account IDs, usernames, roles, statuses, and creation dates.
          </caption>
          <thead>
            <tr>
              <th scope="col">ID</th>
              <th scope="col">Username</th>
              <th scope="col">Role</th>
              <th scope="col">Status</th>
              <th scope="col">Created</th>
            </tr>
          </thead>
          <tbody>
            {rows.length ? (
              rows.map((admin) => (
                <tr key={admin.id}>
                  <td className="admin-accounts-id">{admin.id}</td>
                  <td className="admin-accounts-username">{admin.username}</td>
                  <td>{admin.role}</td>
                  <td>
                    <Badge
                      className={`superadmin-status ${
                        admin.status === 'active'
                          ? 'superadmin-status--success'
                          : 'superadmin-status--neutral'
                      }`}
                      variant="outline"
                    >
                      {admin.status === 'active' ? 'Active' : 'Inactive'}
                    </Badge>
                  </td>
                  <td>{formatCreatedAt(admin.created_at)}</td>
                </tr>
              ))
            ) : (
              <tr className="admin-accounts-empty-row">
                <td colSpan="5" className="admin-accounts-empty">
                  <div className="admin-accounts-empty__content">
                    <UsersEmptyIcon />
                    <h2>{emptyHeading}</h2>
                    <p>{emptyMessage}</p>
                    {search && (
                      <button
                        className="btn btn-outline-primary admin-accounts-empty__action"
                        type="button"
                        onClick={onClearSearch}
                      >
                        Clear search
                      </button>
                    )}
                    {!search && status === 'all' && page === 1 && (
                      <Button
                        className="btn btn-outline-primary admin-accounts-empty__action"
                        variant="outline"
                        type="button"
                        onClick={onRegister}
                      >
                        Register admin
                      </Button>
                    )}
                  </div>
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  )
}

function UsersEmptyIcon() {
  return <UsersRound className="admin-accounts-empty__icon" aria-hidden="true" size={24} />
}

export default function AdminAccounts({ route }) {
  const registrationToggleRef = useRef(null)
  const [filters, setFilters] = useState(readRouteFilters)
  const [searchInput, setSearchInput] = useState(() => readRouteFilters().search)
  const [refreshCount, setRefreshCount] = useState(0)
  const [registrationOpen, setRegistrationOpen] = useState(
    () => route?.registrationOpen === true,
  )
  const requestKey = JSON.stringify([filters.search, refreshCount])
  const [result, setResult] = useState({
    state: 'loading',
    requestKey,
    rows: [],
    error: '',
  })

  const updateRouteFilters = useCallback((nextFilters) => {
    const url = new URL(window.location.href)
    if (nextFilters.search) {
      url.searchParams.set('search', nextFilters.search)
    } else {
      url.searchParams.delete('search')
    }
    if (nextFilters.page > 1) {
      url.searchParams.set('page', String(nextFilters.page))
    } else {
      url.searchParams.delete('page')
    }
    if (nextFilters.status !== 'all') {
      url.searchParams.set('status', nextFilters.status)
    } else {
      url.searchParams.delete('status')
    }
    window.history.pushState(null, '', `${url.pathname}${url.search}`)
    setFilters(nextFilters)
  }, [])

  useEffect(() => {
    function syncRouteFilters() {
      const nextFilters = readRouteFilters()
      setFilters(nextFilters)
      setSearchInput(nextFilters.search)
    }

    window.addEventListener('popstate', syncRouteFilters)
    return () => window.removeEventListener('popstate', syncRouteFilters)
  }, [])

  useEffect(() => {
    const nextSearch = searchInput.trim()
    if (nextSearch === filters.search) return undefined

    const timeoutId = window.setTimeout(() => {
      updateRouteFilters({ ...filters, search: nextSearch, page: 1 })
    }, 300)

    return () => window.clearTimeout(timeoutId)
  }, [filters, searchInput, updateRouteFilters])

  useEffect(() => {
    const controller = new AbortController()

    loadAllAdminAccounts(filters.search, (url) => requestJson(url, {
      signal: controller.signal,
    }))
      .then((rows) => {
        setResult({
          state: 'loaded',
          requestKey,
          rows,
          error: '',
        })
      })
      .catch((error) => {
        if (controller.signal.aborted) return
        setResult({
          state: 'error',
          requestKey,
          rows: [],
          error: error.message,
        })
      })

    return () => controller.abort()
  }, [filters.search, requestKey])

  function clearSearch() {
    setSearchInput('')
    updateRouteFilters({ ...filters, search: '', page: 1 })
  }

  function goToPage(page) {
    updateRouteFilters({ ...filters, page })
  }

  function closeRegistration() {
    setRegistrationOpen(false)
    registrationToggleRef.current?.focus()
    if (
      route?.registrationOpen
      && window.location.pathname === '/super_admin/admins/register'
    ) {
      window.history.replaceState(null, '', '/super_admin/admins')
    }
  }

  function toggleRegistration() {
    if (registrationOpen) {
      closeRegistration()
    } else {
      setRegistrationOpen(true)
    }
  }

  function getPageHref(page) {
    const url = new URL(window.location.href)
    if (filters.search) {
      url.searchParams.set('search', filters.search)
    } else {
      url.searchParams.delete('search')
    }
    if (filters.status !== 'all') {
      url.searchParams.set('status', filters.status)
    } else {
      url.searchParams.delete('status')
    }
    if (page > 1) {
      url.searchParams.set('page', String(page))
    } else {
      url.searchParams.delete('page')
    }
    return `${url.pathname}${url.search}`
  }

  function handlePaginationClick(event, page) {
    if (
      event.button !== 0
      || event.metaKey
      || event.ctrlKey
      || event.shiftKey
      || event.altKey
    ) {
      return
    }

    event.preventDefault()
    goToPage(page)
  }

  const isLoading = result.requestKey !== requestKey || result.state === 'loading'
  const filteredRows = filterAdminAccounts(result.rows, filters.status)
  const pageResult = paginateAdminAccounts(filteredRows, filters.page)

  return (
    <section className="superadmin-page admin-accounts-page" aria-labelledby="adminAccountsTitle">
      <header className="admin-accounts-header">
        <AdminAccountsBreadcrumb />
        <div className="admin-accounts-header__main">
          <div>
            <h1 id="adminAccountsTitle">Admin accounts</h1>
            <p>Manage administrator access for your daycare system.</p>
          </div>
          <Button
            ref={registrationToggleRef}
            className="btn btn-primary admin-accounts-register"
            type="button"
            aria-expanded={registrationOpen}
            aria-controls="admin-registration-panel"
            onClick={toggleRegistration}
          >
            {registrationOpen
              ? <X aria-hidden="true" size={20} />
              : <UserRoundPlus aria-hidden="true" size={20} />}
            <span>{registrationOpen ? 'Close registration' : 'Register admin'}</span>
          </Button>
        </div>
      </header>

      <div
        id="admin-registration-panel"
        role={registrationOpen ? 'region' : undefined}
        aria-labelledby={registrationOpen ? 'registration-title' : undefined}
        hidden={!registrationOpen}
      >
        {registrationOpen && (
          <AdminRegistration embedded onCancel={closeRegistration} />
        )}
      </div>

      <section
        className="admin-accounts-toolbar"
        aria-labelledby="adminAccountsToolbarTitle"
      >
        <h2 id="adminAccountsToolbarTitle">All admins</h2>
        <div className="admin-accounts-toolbar__controls">
          <div className="admin-accounts-search-field">
            <Search aria-hidden="true" size={20} />
            <Input
              type="search"
              id="searchAdmin"
              name="search"
              className="admin-accounts-search-input admin-accounts-search-input--clearable"
              maxLength={100}
              placeholder="Search by username"
              value={searchInput}
              aria-label="Search by username"
              aria-controls="admin-accounts-results"
              onChange={(event) => setSearchInput(event.target.value)}
            />
            {searchInput && (
              <Button
                className="admin-accounts-search-clear"
                variant="ghost"
                type="button"
                aria-label="Clear search"
                onClick={clearSearch}
              >
                <X aria-hidden="true" size={16} />
              </Button>
            )}
          </div>
          <Select
            value={filters.status}
            onValueChange={(status) => updateRouteFilters({ ...filters, status, page: 1 })}
          >
            <SelectTrigger
              id="statusAdmin"
              className="admin-accounts-status-trigger"
              aria-label="Filter by admin status"
            >
              <SelectValue />
            </SelectTrigger>
            <SelectContent className="admin-accounts-status-content">
              <SelectItem value="all">All statuses</SelectItem>
              <SelectItem value="active">Active</SelectItem>
              <SelectItem value="inactive">Inactive</SelectItem>
            </SelectContent>
          </Select>
        </div>
      </section>

      <div id="admin-accounts-results" aria-live="polite" aria-busy={isLoading}>
        {isLoading && (
          <div className="alert alert-info admin-accounts-message" role="status">
            Loading admin accounts.
          </div>
        )}

        {!isLoading && result.state === 'error' && (
          <div className="alert alert-danger admin-accounts-message" role="alert">
            <p>{result.error || 'Admin accounts could not be loaded.'}</p>
            <button
              className="btn btn-outline-primary"
              type="button"
              onClick={() => setRefreshCount((count) => count + 1)}
            >
              Try again
            </button>
          </div>
        )}

        {!isLoading && result.state === 'loaded' && (
          <>
            <AdminAccountsTable
              rows={pageResult.data}
              page={pageResult.page}
              search={filters.search}
              status={filters.status}
              onClearSearch={clearSearch}
              onRegister={() => setRegistrationOpen(true)}
            />
            <div className="admin-accounts-footer">
              <p className="admin-accounts-count">
                {pageResult.total} {pageResult.total === 1 ? 'admin account' : 'admin accounts'}
              </p>
              {(pageResult.hasPrevious || pageResult.hasNext) && (
                <Pagination
                  className="admin-accounts-pagination"
                  aria-label="Admin account pages"
                >
                  <PaginationContent className="admin-accounts-pagination__content">
                    <PaginationItem>
                      <PaginationPrevious
                        text="Previous page"
                        href={getPageHref(pageResult.page - 1)}
                        isDisabled={!pageResult.hasPrevious}
                        onClick={(event) => handlePaginationClick(
                          event,
                          pageResult.page - 1,
                        )}
                      />
                    </PaginationItem>
                    <PaginationItem>
                      <span
                        className="admin-accounts-pagination__current"
                        aria-current="page"
                      >
                        Page {pageResult.page}
                      </span>
                    </PaginationItem>
                    <PaginationItem>
                      <PaginationNext
                        text="Next page"
                        href={getPageHref(pageResult.page + 1)}
                        isDisabled={!pageResult.hasNext}
                        onClick={(event) => handlePaginationClick(
                          event,
                          pageResult.page + 1,
                        )}
                      />
                    </PaginationItem>
                  </PaginationContent>
                </Pagination>
              )}
            </div>
          </>
        )}
      </div>
    </section>
  )
}
