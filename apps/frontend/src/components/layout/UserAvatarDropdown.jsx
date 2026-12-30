import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { User, LogOut, ChevronDown, Settings } from 'lucide-react'
import { useAuth } from '../../core/hooks/useAuth.js'
import { t } from '../../modules/access/language.js'
import RoutePath, { ROLE_SETTINGS_ROUTE } from '../../core/constants/routes.constant.js'

function getInitials(name) {
  if (!name?.trim()) return '?'
  const parts = name.trim().split(/\s+/)
  const initials = parts.length > 1 ? parts[0][0] + parts[parts.length - 1][0] : parts[0][0]
  return initials.toUpperCase()
}

function UserAvatarDropdown() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [isOpen, setIsOpen] = useState(false)
  const containerRef = useRef(null)
  const triggerRef = useRef(null)
  const name = user?.full_name || user?.name || user?.email || t("Account")
  const settingsPath = ROLE_SETTINGS_ROUTE[user?.role]

  useEffect(() => {
    if (!isOpen) return

    const handleClickOutside = (event) => {
      if (containerRef.current && !containerRef.current.contains(event.target)) {
        setIsOpen(false)
      }
    }

    const handleEscape = (event) => {
      if (event.key !== 'Escape') return
      event.stopPropagation()
      setIsOpen(false)
      triggerRef.current?.focus()
    }

    document.addEventListener('mousedown', handleClickOutside)
    document.addEventListener('keydown', handleEscape)
    return () => {
      document.removeEventListener('mousedown', handleClickOutside)
      document.removeEventListener('keydown', handleEscape)
    }
  }, [isOpen])

  const handleViewProfile = () => {
    setIsOpen(false)
    navigate(user?.role === 'DOCTOR' ? RoutePath.DOCTOR_PROFILE : RoutePath.PROFILE)
  }

  const handleLogout = async () => {
    setIsOpen(false)
    await logout()
    navigate(RoutePath.LOGIN)
  }

  return (
    <div ref={containerRef} className="relative">
      <button
        ref={triggerRef}
        type="button"
        aria-label={t("Account menu")}
        onClick={() => setIsOpen((prev) => !prev)}
        className="flex min-h-11 max-w-48 items-center gap-2 rounded-xl px-1.5 transition hover:bg-primary-soft sm:px-2"
        aria-expanded={isOpen}
      >
        <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-[#1b4332] text-xs font-semibold text-white">
          {getInitials(name)}
        </span>
        <span className="hidden min-w-0 truncate text-sm font-semibold text-foreground lg:block">{name}</span>
        <ChevronDown className={`hidden size-4 shrink-0 text-muted-foreground transition-transform sm:block ${isOpen ? 'rotate-180' : ''}`} />
      </button>

      {isOpen && (
        <div
          className="absolute right-0 z-50 mt-2 w-60 max-w-[calc(100vw-1.5rem)] overflow-hidden rounded-xl border border-border bg-card shadow-lg"
        >
          <div className="border-b border-border px-4 py-3">
            <p className="truncate text-sm font-semibold text-foreground">
              {name}
            </p>
            <p className="truncate text-xs text-muted-foreground">{user?.email}</p>
          </div>

          <button
            type="button"
            onClick={handleViewProfile}
            className="flex w-full items-center gap-2 px-4 py-2.5 text-sm font-medium text-foreground transition hover:bg-muted"
          >
            <User className="size-4" />
            {t("View Profile")}
          </button>

          {settingsPath && (
            <button type="button" onClick={() => { setIsOpen(false); navigate(settingsPath) }}
              className="flex min-h-11 w-full items-center gap-2 px-4 py-2.5 text-sm font-medium text-foreground hover:bg-muted">
              <Settings className="size-4" aria-hidden="true" />
              {t("Settings")}
            </button>
          )}

          <button
            type="button"
            onClick={handleLogout}
            className="flex w-full items-center gap-2 px-4 py-2.5 text-sm font-medium text-destructive transition hover:bg-muted"
          >
            <LogOut className="size-4" />
            {t("Logout")}
          </button>
        </div>
      )}
    </div>
  )
}

export default UserAvatarDropdown
