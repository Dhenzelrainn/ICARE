import { useEffect, useRef, useState } from 'react'
import { ChevronLeft, ChevronRight, LogOut, Menu } from 'lucide-react'
import { requestJson } from '../lib/api.js'
import { Badge } from './ui/badge.jsx'
import './AnnouncementsNavigation.css'
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarInset,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarProvider,
  SidebarTrigger,
} from './ui/sidebar.jsx'
import { ROLE_NAVIGATION } from './roleNavigation.js'

const ROLE_SHELL_MOBILE_QUERY = '(max-width: 767px)'

export function RoleShellLayout({
  roleConfig,
  activePage,
  children,
  desktopExpanded,
  mobileOpen,
  isMobile,
  unreadCount,
}) {
  const {
    bodyClass,
    sidebarLabel,
    navigationLabel,
    brandHref,
    brandImage,
    logout,
    navigationGroups,
  } = roleConfig
  const sidebarToggleRef = useRef(null)
  const menuTriggerRef = useRef(null)
  const previousMobileOpen = useRef(false)
  const csrfToken = document
    .querySelector('meta[name="csrf-token"]')
    ?.getAttribute('content') ?? ''

  useEffect(() => {
    document.body.classList.add(bodyClass, 'role-shell')
    return () => document.body.classList.remove(bodyClass, 'role-shell')
  }, [bodyClass])

  useEffect(() => {
    document.body.classList.toggle('navigation-open', isMobile && mobileOpen)
    return () => document.body.classList.remove('navigation-open')
  }, [isMobile, mobileOpen])

  useEffect(() => {
    if (isMobile && mobileOpen) {
      sidebarToggleRef.current?.focus()
    } else if (isMobile && previousMobileOpen.current) {
      window.requestAnimationFrame(() => menuTriggerRef.current?.focus())
    }
    previousMobileOpen.current = mobileOpen
  }, [isMobile, mobileOpen])

  const expanded = isMobile ? mobileOpen : desktopExpanded

  return (
    <>
      <a className="skip-link" href="#main-content">
        Skip to main content
      </a>

      <SidebarTrigger
        ref={menuTriggerRef}
        className="floating-btn"
        type="button"
        aria-label="Open navigation"
        aria-controls="sidebar"
        aria-expanded={mobileOpen}
        hidden={!isMobile || mobileOpen}
      >
        <Menu aria-hidden="true" size={20} />
        <span>Menu</span>
      </SidebarTrigger>

      <Sidebar
        id="sidebar"
        aria-label={sidebarLabel}
        className="role-sidebar"
        collapsible="icon"
        side="left"
      >
        <SidebarHeader className="sidebar-header">
          <a className="sidebar-brand" href={brandHref}>
            <img
              src={brandImage.src}
              width={brandImage.width}
              height={brandImage.height}
              alt={brandImage.alt}
            />
          </a>
          <SidebarTrigger
            ref={sidebarToggleRef}
            className="toggle-btn"
            type="button"
            aria-label={
              isMobile
                ? 'Close navigation'
                : desktopExpanded
                  ? 'Collapse navigation'
                  : 'Expand navigation'
            }
            aria-controls="sidebar"
            aria-expanded={expanded}
            title={
              isMobile
                ? 'Close navigation'
                : desktopExpanded
                  ? 'Collapse navigation'
                  : 'Expand navigation'
            }
          >
            {isMobile || desktopExpanded
              ? <ChevronLeft aria-hidden="true" size={20} />
              : <ChevronRight aria-hidden="true" size={20} />}
          </SidebarTrigger>
        </SidebarHeader>

        <SidebarContent className="role-sidebar-content">
          <nav className="sidebar-nav" aria-label={navigationLabel}>
            {navigationGroups.map((group) => (
              <SidebarGroup className="role-sidebar-group" key={group.label}>
                <SidebarGroupLabel className="nav-section-label">
                  {group.label}
                </SidebarGroupLabel>
                <SidebarGroupContent>
                   <SidebarMenu className="role-sidebar-menu">
                    {group.links.map(({
                      label,
                      href,
                      page,
                      Icon,
                      comingSoon,
                      showUnreadCount,
                    }) => {
                      const isCurrent = !comingSoon && page === activePage
                      const hasUnreadCount = showUnreadCount
                        && Number.isSafeInteger(unreadCount)
                        && unreadCount > 0
                      const visibleUnreadCount = unreadCount > 99
                        ? '99+'
                        : unreadCount
                      return (
                        <SidebarMenuItem className="role-sidebar-item" key={label}>
                          <SidebarMenuButton
                            className={`role-sidebar-link${comingSoon ? ' role-sidebar-link--coming-soon h-auto disabled:pointer-events-auto disabled:opacity-100 disabled:cursor-not-allowed' : ''}`}
                            isActive={isCurrent}
                            disabled={comingSoon}
                            aria-label={comingSoon ? `${label}, Coming soon` : undefined}
                            render={comingSoon
                              ? <button type="button" title={`${label}, Coming soon`} />
                              : (
                                <a
                                  href={href}
                                  aria-current={isCurrent ? 'page' : undefined}
                                  aria-label={hasUnreadCount
                                    ? `${label}, ${unreadCount} unread`
                                    : undefined}
                                  title={label}
                                />
                              )}
                          >
                            <Icon aria-hidden="true" size={20} />
                            <span className={`role-sidebar-link__label${comingSoon ? ' role-sidebar-link__label--coming-soon' : ''}`}>
                              {label}
                            </span>
                            {hasUnreadCount && (
                              <Badge
                                variant="outline"
                                className="role-sidebar-unread-count"
                                aria-hidden="true"
                              >
                                {visibleUnreadCount}
                              </Badge>
                            )}
                            {comingSoon && (
                              <span className="role-sidebar-link__status">Coming soon</span>
                            )}
                          </SidebarMenuButton>
                        </SidebarMenuItem>
                      )
                    })}
                  </SidebarMenu>
                </SidebarGroupContent>
              </SidebarGroup>
            ))}
          </nav>
        </SidebarContent>

        <SidebarFooter className="sidebar-footer">
          <form action={logout.action} method={logout.method}>
            <input type="hidden" name="csrf_token" value={csrfToken} />
            <SidebarMenu className="role-sidebar-menu">
              <SidebarMenuItem>
                <SidebarMenuButton
                  className="role-sidebar-link logout-button"
                  render={
                    <button
                      type="submit"
                      aria-label={logout.label}
                      title={logout.label}
                    />
                  }
                >
                  <LogOut aria-hidden="true" size={20} />
                  <span className="role-sidebar-link__label">{logout.label}</span>
                </SidebarMenuButton>
              </SidebarMenuItem>
            </SidebarMenu>
          </form>
        </SidebarFooter>
      </Sidebar>

      <SidebarInset
        className="main"
        id="main-content"
        inert={isMobile && mobileOpen}
      >
        {children}
        <footer className="role-page-footer">
          <a href="/privacy-notice">Privacy Notice</a>
        </footer>
      </SidebarInset>
    </>
  )
}

export function RoleShell({ role, activePage, children }) {
  const roleConfig = ROLE_NAVIGATION[role]
  if (!roleConfig) throw new Error(`Unsupported role shell: ${role}`)

  const [desktopExpanded, setDesktopExpanded] = useState(true)
  const [mobileOpen, setMobileOpen] = useState(false)
  const [unreadCount, setUnreadCount] = useState(null)
  const [isMobile, setIsMobile] = useState(
    () =>
      typeof window !== 'undefined' &&
      window.matchMedia(ROLE_SHELL_MOBILE_QUERY).matches,
  )

  useEffect(() => {
    const mediaQuery = window.matchMedia(ROLE_SHELL_MOBILE_QUERY)
    const syncViewport = (event) => {
      setIsMobile(event.matches)
      setMobileOpen(false)
      setDesktopExpanded(true)
    }

    mediaQuery.addEventListener('change', syncViewport)
    return () => mediaQuery.removeEventListener('change', syncViewport)
  }, [])

  useEffect(() => {
    let active = true

    const refreshUnreadCount = async () => {
      try {
        const response = await requestJson('/api/announcements/unread-count')
        const count = response?.data?.count
        if (active && Number.isSafeInteger(count) && count >= 0) {
          setUnreadCount(count)
        }
      } catch {
        // Keep the last known count when the endpoint is temporarily unavailable.
      }
    }
    const refreshWhenVisible = () => {
      if (document.visibilityState === 'visible') refreshUnreadCount()
    }

    refreshUnreadCount()
    const intervalId = window.setInterval(refreshUnreadCount, 60_000)
    window.addEventListener('focus', refreshUnreadCount)
    window.addEventListener(
      'icare:announcements-changed',
      refreshUnreadCount,
    )
    document.addEventListener('visibilitychange', refreshWhenVisible)

    return () => {
      active = false
      window.clearInterval(intervalId)
      window.removeEventListener('focus', refreshUnreadCount)
      window.removeEventListener(
        'icare:announcements-changed',
        refreshUnreadCount,
      )
      document.removeEventListener('visibilitychange', refreshWhenVisible)
    }
  }, [])

  return (
    <SidebarProvider
      defaultOpen
      open={desktopExpanded}
      onOpenChange={setDesktopExpanded}
      openMobile={mobileOpen}
      onOpenMobileChange={setMobileOpen}
      className="role-sidebar-layout"
      style={{
        '--sidebar-width': '250px',
        '--sidebar-width-icon': '76px',
      }}
      persistState={false}
      keyboardShortcut={null}
    >
      <RoleShellLayout
        roleConfig={roleConfig}
        activePage={activePage}
        desktopExpanded={desktopExpanded}
        mobileOpen={mobileOpen}
        isMobile={isMobile}
        unreadCount={unreadCount}
      >
        {children}
      </RoleShellLayout>
    </SidebarProvider>
  )
}
