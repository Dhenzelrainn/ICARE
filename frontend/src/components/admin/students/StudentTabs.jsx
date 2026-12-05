const STUDENT_TABS = [
  ['records', 'Student Records', '/admin_students'],
  ['studentAccounts', 'Student Accounts', '/admin_students_accounts'],
  ['archivedStudents', 'Archive', '/admin/archived_students'],
  ['graduatedStudents', 'Graduated', '/admin_graduated_students'],
]

// Each view is its own protected URL, so these are links, not in-page tabs.
export function StudentTabs({ active }) {
  return (
    <nav className="admin-students-tabs" aria-label="Student views">
      {STUDENT_TABS.map(([view, label, href]) => (
        <a key={view} href={href} aria-current={view === active ? 'page' : undefined}>{label}</a>
      ))}
    </nav>
  )
}
