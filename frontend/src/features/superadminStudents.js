export function getStudentName(student) {
  return [student.first_name, student.last_name]
    .map((part) => String(part ?? '').trim())
    .filter(Boolean)
    .join(' ')
}

export function getStudentYear(student) {
  const year = String(student.enrolled_at ?? '').slice(0, 4)
  return /^\d{4}$/.test(year) ? year : ''
}

export function filterStudents(students, search, year) {
  const query = String(search ?? '').trim().toLocaleLowerCase()
  const selectedYear = String(year ?? '')
  const words = query ? query.split(/\s+/) : []

  return students.filter((student) => {
    const searchableText = [
      student.id,
      getStudentName(student),
      student.section,
      student.status,
    ].map((value) => String(value ?? '')).join(' ').toLocaleLowerCase()

    const matchesSearch = words.every((word) => searchableText.includes(word))
    const matchesYear = !selectedYear || getStudentYear(student) === selectedYear
    return matchesSearch && matchesYear
  })
}
