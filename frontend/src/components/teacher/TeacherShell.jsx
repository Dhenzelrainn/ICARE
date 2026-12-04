import { RoleShell } from '../shared/RoleShell.jsx'

export function TeacherShell({ activePage, children }) {
  return (
    <RoleShell role="Teacher" activePage={activePage}>
      {children}
    </RoleShell>
  )
}
