export const noFilters = { search: '', year: '', status: '', program: '', method: '' }

export const methodLabels = { online: 'Online', assisted_walk_in: 'Assisted Walk-in' }

// The list holds the newest 200 applications, so filtering it here is enough.
export function filterApplications(applications, { search, year, status, program, method }) {
  const wanted = search.trim().toLocaleLowerCase('en-PH')
  return applications.filter((application) => (
    (!year || application.school_year === year)
    && (!status || application.status === status)
    && (!program || application.program === program)
    && (!method || application.enrollment_method === method)
    && (!wanted || [application.child_name, application.reference]
      .some((value) => value.toLocaleLowerCase('en-PH').includes(wanted)))
  ))
}

// Filter choices come from the loaded rows, so no choice can lead to a dead end by itself.
export const choicesFor = (applications, key) => (
  [...new Set(applications.map((application) => application[key]))].sort()
)

export const statusTone = (status) => ({
  Approved: 'success', Enrolled: 'success', Rejected: 'error',
  'Pending Review': 'warning', 'Requires Correction': 'warning', 'Under Review': 'info',
}[status] ?? 'neutral')
