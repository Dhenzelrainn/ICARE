import assert from 'node:assert/strict'
import test from 'node:test'
import {
  buildAdminAccountsUrl,
  filterAdminAccounts,
  isAdminAccountsPayload,
  loadAllAdminAccounts,
  paginateAdminAccounts,
} from './adminAccounts.js'

test('Admin Accounts URL keeps trimmed search and omits the first page', () => {
  assert.equal(
    buildAdminAccountsUrl('  North Admin  ', 1),
    '/api/superadmin/admins?search=North+Admin',
  )
})

test('Admin Accounts URL includes the selected page', () => {
  assert.equal(
    buildAdminAccountsUrl('', 3),
    '/api/superadmin/admins?page=3',
  )
})

test('Admin Accounts loads every server page for a trimmed username search', async () => {
  const pageOne = {
    id: 'admin-one',
    username: 'north.active',
    role: 'Admin',
    status: 'active',
    created_at: '2026-11-20T10:00:00+00:00',
  }
  const pageTwo = {
    id: 'admin-two',
    username: 'north.inactive',
    role: 'Admin',
    status: 'inactive',
    created_at: '2026-11-19T10:00:00+00:00',
  }
  const calls = []
  const rows = await loadAllAdminAccounts('  north  ', async (url) => {
    calls.push(url)
    const page = new URL(url, 'http://localhost').searchParams.get('page')

    return {
      data: [page === '2' ? pageTwo : pageOne],
      pagination: {
        page: page === '2' ? 2 : 1,
        pageSize: 100,
        hasPrevious: page === '2',
        hasNext: page !== '2',
      },
      search: 'north',
    }
  })

  assert.deepEqual(rows, [pageOne, pageTwo])
  assert.deepEqual(calls, [
    '/api/superadmin/admins?search=north',
    '/api/superadmin/admins?search=north&page=2',
  ])
})

test('Admin Accounts combines username matches with the selected status', () => {
  const usernameMatches = [
    { id: '1', username: 'north.active', status: 'active' },
    { id: '2', username: 'north.inactive', status: 'inactive' },
    { id: '3', username: 'south.active', status: 'active' },
  ].filter((row) => row.username.startsWith('north'))

  assert.deepEqual(
    filterAdminAccounts(usernameMatches, 'active'),
    [{ id: '1', username: 'north.active', status: 'active' }],
  )
  assert.deepEqual(filterAdminAccounts(usernameMatches, 'all'), usernameMatches)
})

test('Admin Accounts paginates filtered records and clamps out-of-range pages', () => {
  const rows = Array.from({ length: 201 }, (_, index) => ({ id: index }))
  const secondPage = paginateAdminAccounts(rows, 2)
  const lastPage = paginateAdminAccounts(rows, 9)

  assert.equal(secondPage.total, 201)
  assert.equal(secondPage.page, 2)
  assert.equal(secondPage.data.length, 100)
  assert.equal(secondPage.data[0].id, 100)
  assert.equal(secondPage.hasPrevious, true)
  assert.equal(secondPage.hasNext, true)
  assert.equal(lastPage.page, 3)
  assert.equal(lastPage.data.length, 1)
  assert.equal(lastPage.hasNext, false)
})

test('Admin Accounts payload accepts only the approved row fields', () => {
  const payload = {
    data: [
      {
        id: 'admin-id',
        username: 'admin.one',
        role: 'Admin',
        status: 'active',
        created_at: '2026-11-20T10:00:00+00:00',
      },
    ],
    pagination: {
      page: 1,
      pageSize: 100,
      hasPrevious: false,
      hasNext: false,
    },
    search: '',
  }

  assert.equal(isAdminAccountsPayload(payload), true)
  assert.equal(
    isAdminAccountsPayload({
      ...payload,
      data: [{ ...payload.data[0], email: 'private@example.test' }],
    }),
    false,
  )
  assert.equal(
    isAdminAccountsPayload({
      ...payload,
      data: [{ ...payload.data[0], status: 'archived' }],
    }),
    false,
  )
})

test('Admin Accounts rejects a broken page sequence when loading all results', async () => {
  await assert.rejects(
    loadAllAdminAccounts('north', async () => ({
      data: [],
      pagination: {
        page: 1,
        pageSize: 100,
        hasPrevious: false,
        hasNext: true,
      },
      search: 'north',
    })),
    /Admin accounts are unavailable/,
  )
})
