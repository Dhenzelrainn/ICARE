import { RoleShell } from '../shared/RoleShell.jsx'

export function StudentShell({ activePage, children }) {
  return (
    <RoleShell role="Student" activePage={activePage}>
      {children}
    </RoleShell>
  )
}
