import { useAuth } from '../core/hooks/useAuth'
import OfflineEntries from '../modules/access/OfflineEntries'
import { sync, device, queue } from '../modules/access/storage'
import { language, t } from '../modules/access/language'
import { useEffect, useState } from 'react'
import { Outlet } from 'react-router-dom'
import Sidebar from '../components/layout/Sidebar.jsx'
import Navbar from '../components/layout/Navbar.jsx'




const DashboardLayout = () => {
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false)

  const [compact, setCompact] = useState(false)
  const { user } = useAuth()
  useEffect(() => {
    if (!mobileSidebarOpen) return
    function closeOnEscape(event) {
      if (event.key !== 'Escape') return
      setMobileSidebarOpen(false)
      document.querySelector('button[aria-controls="dashboard-sidebar"][aria-expanded="true"]')?.focus()
    }
    window.addEventListener('keydown', closeOnEscape)
    return () => window.removeEventListener('keydown', closeOnEscape)
  }, [mobileSidebarOpen])
  return user ? <AccountLayout user={user} key={user.id} compact={compact} setCompact={setCompact} mobileSidebarOpen={mobileSidebarOpen} setMobileSidebarOpen={setMobileSidebarOpen}/> : null
}

function AccountLayout({user, compact, setCompact, mobileSidebarOpen, setMobileSidebarOpen}) {
  const [offline, setOffline] = useState(!navigator.onLine || user.offline)
  const [pending, setPending] = useState(0)
  const farmer = user.role === 'FARMER'
  const id = user.id
  useEffect(() => {
    document.documentElement.lang = language()
    function refresh() { if (farmer) setPending(queue(id).length) }
    function retry() {
      refresh()
      if (farmer && navigator.onLine) sync(id).catch(refresh)
    }
    function reconnect() {
      if (user.offline) return location.reload()
      setOffline(false)
      retry()
    }
    function disconnect() { setOffline(true) }
    retry()
    window.addEventListener('online', reconnect)
    window.addEventListener('offline', disconnect)
    window.addEventListener('queuechange', refresh)
    window.addEventListener('storage', refresh)
    window.addEventListener('focus', retry)
    return () => {
      window.removeEventListener('online', reconnect)
      window.removeEventListener('offline', disconnect)
      window.removeEventListener('queuechange', refresh)
      window.removeEventListener('storage', refresh)
      window.removeEventListener('focus', retry)
    }
  }, [farmer, id, user.offline])
  return (
    <div className="dairy-shell min-h-screen">
      <a href="#dairy-main" className="sr-only focus:not-sr-only focus:absolute focus:z-[60] focus:bg-white focus:p-3">Skip to content</a>
      <Navbar
        sidebarOpen={mobileSidebarOpen}
        compact={compact}
        onToggleCompact={() => setCompact(value => !value)}
        onToggleSidebar={() => setMobileSidebarOpen((open) => !open)}
      />

      <div className="relative flex min-w-0">
        {mobileSidebarOpen && (
          <button
            type="button"
            aria-label="Close navigation menu"
            className="fixed inset-0 z-40 bg-black/40 lg:hidden"
            onClick={() => setMobileSidebarOpen(false)}
          />
        )}
        <Sidebar
          mobileOpen={mobileSidebarOpen}
          compact={compact}
          onNavigate={() => setMobileSidebarOpen(false)}
        />

        <main onInput={e => e.target.setCustomValidity?.('')} onInvalid={e => {
          if (language() !== 'en') e.target.setCustomValidity(t(e.target.validity.valueMissing ? 'Required field' : 'Invalid value'))
        }} id="dairy-main" className="dairy-content min-w-0 flex-1 px-3 py-3 sm:px-5 sm:py-4">
          {!offline && pending > 0 && <a className="block rounded-lg bg-amber-50 p-2 underline" href="/farmer/settings">{t('Pending')} - {pending}</a>}
          {offline ? farmer && device(id) ? <OfflineEntries key={id}/> : <p>{t('Set up online in Settings')}</p> : <Outlet />}
        </main>
      </div>
    </div>
  );
};

export default DashboardLayout

