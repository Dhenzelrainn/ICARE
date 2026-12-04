import { RoleShell } from '../shared/RoleShell.jsx'

export function SuperAdminShell({ activePage, children }) {
  return (
    <RoleShell role="SuperAdmin" activePage={activePage}>
      {children}
    </RoleShell>
  )
}
