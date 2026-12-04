export function getAdminTeacherName(teacher) {
  return [teacher.first_name, teacher.surname]
    .map((part) => String(part ?? '').trim())
    .filter(Boolean)
    .join(' ')
}

export function filterAdminTeachers(teachers, search) {
  const query = String(search ?? '').trim().toLocaleLowerCase()
  if (!query) return teachers

  return teachers.filter((teacher) =>
    getAdminTeacherName(teacher).toLocaleLowerCase().includes(query),
  )
}

export function buildAdminTeachersSearchUrl(currentUrl, search) {
  const url = new URL(currentUrl)
  const query = String(search ?? '').trim()

  if (query) url.searchParams.set('search', query)
  else url.searchParams.delete('search')

  return `${url.pathname}${url.search}${url.hash}`
}
