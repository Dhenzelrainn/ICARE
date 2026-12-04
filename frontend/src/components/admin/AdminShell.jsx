import { RoleShell } from '../shared/RoleShell.jsx'

export function AdminShell({ activePage, children }) {
  return (
    <RoleShell role="Admin" activePage={activePage}>
      {children}
    </RoleShell>
  )
}
