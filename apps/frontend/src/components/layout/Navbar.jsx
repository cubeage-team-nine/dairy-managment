// src/components/layout/Navbar.jsx

import { Link, NavLink, useLocation } from "react-router-dom";
import { Bell, Menu, PanelLeftClose, PanelLeftOpen, X } from "lucide-react";
import { useState } from "react";

import RoutePath, { ROLE_HOME_ROUTE } from "../../core/constants/routes.constant.js";
import { useAuth } from "../../core/hooks/useAuth.js";
import { ROLE_LABELS } from "../../core/constants/app.constants.js";
import { t } from "../../modules/access/language.js";
import { sidebarMenus } from "./sidebar.config.js";
import Logo from "./Logo.jsx";
import UserAvatarDropdown from "./UserAvatarDropdown.jsx";

const navLinks = [
  {
    label: "Home",
    path: RoutePath.HOME,
  },
  {
    label: "About Us",
    path: RoutePath.ABOUT,
  },
  {
    label: "Features",
    path: RoutePath.FEATURES,
  },
  {
    label: "Contact Us",
    path: RoutePath.CONTACT,
  },
];

const notificationRoutes = {
  ADMIN: RoutePath.ADMIN_NOTIFICATIONS,
  FARMER: RoutePath.FARMER_NOTIFICATIONS,
  DOCTOR: RoutePath.DOCTOR_NOTIFICATIONS,
};

export default function Navbar({ onToggleSidebar, sidebarOpen = false, compact = false, onToggleCompact }) {
  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const { isAuthenticated, user } = useAuth();
  const { pathname } = useLocation();

  if (isAuthenticated) {
    const role = user?.role;
    const homePath = ROLE_HOME_ROUTE[role] ?? RoutePath.HOME;
    const notificationsPath = notificationRoutes[role];
    const module = sidebarMenus[role]?.find(item => item.path === pathname);
    const title = module ? t(module.label) : pathname === RoutePath.PROFILE ? t("Profile") : "GauVikas";
    const roleLabel = ROLE_LABELS[role];

    return (
      <header className="sticky top-0 z-50 border-b border-border bg-white print:hidden">
        <div className="flex h-16 min-w-0 items-center gap-2 px-3 sm:gap-4 sm:px-6">
          {onToggleCompact && (
            <button type="button" onClick={onToggleCompact} aria-controls="dashboard-sidebar"
              aria-expanded={!compact} aria-label={compact ? "Expand navigation" : "Collapse navigation"}
              className="hidden size-10 shrink-0 items-center justify-center rounded-lg text-[#1b4332] hover:bg-primary-soft lg:inline-flex">
              {compact ? <PanelLeftOpen size={20} aria-hidden="true" /> : <PanelLeftClose size={20} aria-hidden="true" />}
            </button>
          )}
          {onToggleSidebar && (
            <button type="button" onClick={onToggleSidebar} aria-controls="dashboard-sidebar"
              aria-expanded={sidebarOpen} aria-label={sidebarOpen ? "Close navigation menu" : "Open navigation menu"}
              className="inline-flex size-10 shrink-0 items-center justify-center rounded-lg text-[#1b4332] hover:bg-primary-soft lg:hidden">
              {sidebarOpen ? <X size={22} aria-hidden="true" /> : <Menu size={22} aria-hidden="true" />}
            </button>
          )}
          <Link to={homePath} aria-label="GauVikas dashboard"
            className="shrink-0 rounded-lg focus-visible:outline-2 focus-visible:outline-primary">
            <Logo compact />
          </Link>

          <div className="min-w-0 flex-1 border-l border-border pl-2 sm:pl-4">
            {roleLabel && <p className="hidden truncate text-xs text-muted-foreground sm:block">{t(roleLabel)}</p>}
            <p className="truncate text-xs font-bold text-[#1b4332] sm:text-base" title={title}>{title}</p>
          </div>

          <div className="flex shrink-0 items-center gap-1 sm:gap-3">
            {notificationsPath && (
              <NavLink to={notificationsPath} aria-label={t("Notifications & Reminders")}
                title={t("Notifications & Reminders")}
                className={({ isActive }) => "inline-flex size-10 items-center justify-center rounded-lg text-[#1b4332] hover:bg-primary-soft" + (isActive ? " bg-primary-soft" : "")}>
                <Bell size={20} aria-hidden="true" />
              </NavLink>
            )}
            <UserAvatarDropdown />
          </div>
        </div>
      </header>
    );
  }

  return (
    <header className="sticky top-0 z-50 border-b border-border bg-background/95 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">

        {/* Logo */}
        <Link
          to={RoutePath.HOME}
          className="flex items-center"
          onClick={() => setIsMenuOpen(false)}
        >
          <Logo />
        </Link>

        {/* Desktop Navigation */}
        <nav className="hidden items-center gap-8 md:flex">
          {navLinks.map((link) => (
            <NavLink
              key={link.label}
              to={link.path}
              className={({ isActive }) =>
                `text-sm font-medium transition-colors ${
                  isActive
                    ? "text-primary"
                    : "text-muted-foreground hover:text-primary"
                }`
              }
            >
              {link.label}
            </NavLink>
          ))}
        </nav>

        {/* Desktop Actions */}
        <div className="hidden items-center gap-3 md:flex">
          <Link
            to={RoutePath.LOGIN}
            className="rounded-lg bg-primary px-5 py-2.5 text-sm font-semibold text-primary-foreground transition-colors hover:bg-primary/90"
          >
            Login
          </Link>
        </div>

        {/* Mobile Menu Button */}
        <button
          type="button"
          onClick={() => setIsMenuOpen((prev) => !prev)}
          className="rounded-lg p-2 text-foreground hover:bg-muted md:hidden"
          aria-label={isMenuOpen ? "Close menu" : "Open menu"}
        >
          {isMenuOpen ? (
            <X className="size-6" />
          ) : (
            <Menu className="size-6" />
          )}
        </button>
      </div>

      {/* Mobile Navigation */}
      {isMenuOpen && (
        <div className="border-t border-border bg-background md:hidden">
          <nav className="mx-auto max-w-7xl px-4 py-4 sm:px-6">
            <div className="flex flex-col gap-1">
              {navLinks.map((link) => (
                <NavLink
                  key={link.label}
                  to={link.path}
                  onClick={() => setIsMenuOpen(false)}
                  className={({ isActive }) =>
                    `rounded-lg px-4 py-3 text-sm font-medium transition-colors ${
                      isActive
                        ? "bg-primary/10 text-primary"
                        : "text-foreground hover:bg-muted"
                    }`
                  }
                >
                  {link.label}
                </NavLink>
              ))}

              <div className="mt-3 flex flex-col gap-2 border-t border-border pt-4">
                <Link
                  to={RoutePath.LOGIN}
                  onClick={() => setIsMenuOpen(false)}
                  className="rounded-lg px-4 py-3 text-center text-sm font-medium text-foreground hover:bg-muted"
                >
                  Login
                </Link>
                <Link
                  to={RoutePath.SIGNUP}
                  onClick={() => setIsMenuOpen(false)}
                  className="rounded-lg bg-primary px-4 py-3 text-center text-sm font-semibold text-primary-foreground hover:bg-primary/90"
                >
                  Register
                </Link>
              </div>
            </div>
          </nav>
        </div>
      )}
    </header>
  );
}
