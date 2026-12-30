import { t } from '../../modules/access/language'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { LogOut } from 'lucide-react'
import { useAuth } from '../../core/hooks/useAuth.js'
import { ROLE_LABELS } from '../../core/constants/app.constants.js'
import RoutePath from '../../core/constants/routes.constant.js'
import { sidebarMenus } from './sidebar.config.js'

function Sidebar({ mobileOpen = false, compact = false, onNavigate }) {
  const { user, logout } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()
  const menuItems = user ? sidebarMenus[user.role] ?? [] : []

  const handleLogout = async () => {
    await logout()
    navigate(RoutePath.HOME)
  }

  return (
    <aside
      id="dashboard-sidebar"
      aria-label="Main navigation"
      style={compact ? { "--sidebar-compact-width": "4.5rem" } : undefined}
      className={`fixed bottom-0 left-0 top-16 z-50 flex h-[calc(100dvh-4rem)] w-[min(17rem,87vw)] shrink-0 flex-col border-r border-border bg-card transition-transform duration-200 lg:sticky lg:bottom-auto lg:top-16 lg:z-auto lg:h-[calc(100dvh-4rem)] lg:translate-x-0 lg:transition-none lg:w-(--sidebar-compact-width,17rem) ${
        mobileOpen ? 'visible translate-x-0' : 'invisible -translate-x-full lg:visible lg:translate-x-0'
      }`}
    >
      <nav className={`dairy-navigation flex-1 space-y-1 overflow-y-auto overscroll-contain p-3 ${compact ? "lg:px-2" : ""}`}>
        {menuItems.map((item) => {
          const Icon = item.icon
          const isActive = location.pathname === item.path

          return (
            <Link
              key={item.path}
              to={item.path}
              onClick={onNavigate}
              aria-current={isActive ? "page" : undefined}
              title={compact ? t(item.label) : undefined}
              className={`flex min-h-11 items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                isActive
                  ? 'bg-primary-soft text-primary'
                  : 'text-muted-foreground hover:bg-muted hover:text-foreground'
              }`}
            >
              {Icon && <Icon className="size-[18px] shrink-0" />}
              <span className={compact ? "break-words lg:sr-only" : "break-words"}>{t(item.label)}</span>
            </Link>
          )
        })}
      </nav>

      {user && (
        <div className="border-t border-border p-4">
          <div className={compact ? "mb-3 min-w-0 lg:sr-only" : "mb-3 min-w-0"}>
            <p className="truncate text-sm font-semibold text-foreground">{user.name}</p>
            <p className="text-xs text-muted-foreground">{ROLE_LABELS[user.role]}</p>
          </div>

          <button
            type="button"
            onClick={handleLogout}
            className="flex w-full items-center gap-2 rounded-md px-3 py-2 text-sm font-medium text-muted-foreground transition-colors hover:bg-muted hover:text-destructive"
          >
            <LogOut className="size-4" />
            <span className={compact ? "lg:sr-only" : ""}>{t("Logout")}</span>
          </button>
        </div>
      )}
    </aside>
  )
}

export default Sidebar
