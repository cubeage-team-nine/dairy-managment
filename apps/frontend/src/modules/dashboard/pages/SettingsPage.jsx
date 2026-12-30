import { useEffect, useState } from 'react'
import { useAuth } from '../../../core/hooks/useAuth'
import api, { sessionToken } from '../../../core/services/api'
import { device, trust } from '../../access/storage'
import { t, language, chooseLanguage } from '../../access/language'
import OfflineEntries from '../../access/OfflineEntries'

export default function SettingsPage() {
  const { user } = useAuth()
  const [scope, setScope] = useState(null)
  const [plans, setPlans] = useState([])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const farmer = user.role === 'FARMER'
  const admin = user.role === 'ADMIN'
  const [ready, setReady] = useState(() => farmer && !!device(user.id))
  useEffect(() => {
    if (!navigator.onLine || (!admin && !farmer)) return
    api.get(admin ? '/admin/plans' : '/farmer/access')
      .then(({data}) => admin ? setPlans(data.sort((a,b) => a.name.localeCompare(b.name) || a.id.localeCompare(b.id))) : setScope(data))
      .catch(() => setError('Unable to load'))
  }, [admin, farmer])
  async function assign(id, plan) {
    setBusy(true)
    setError('')
    try {
      await api.put('/admin/plans/' + id, {plan})
      setPlans(rows => rows.map(row => row.id === id ? {...row, plan} : row))
    } catch { setError('Unable to save') }
    finally { setBusy(false) }
  }
  async function setup() {
    setBusy(true)
    setError('')
    try {
      if (import.meta.env.DEV) { setError("Offline setup requires a production build on HTTPS or localhost."); return }
      if (!navigator.serviceWorker) throw Error()
      await Promise.race([navigator.serviceWorker.ready, new Promise((_, reject) => setTimeout(reject, 12000))])
      const {data} = await api.get('/farmer/access')
      trust(data, sessionToken())
      setScope(data)
      setReady(true)
    } catch { setError('Offline setup failed') }
    finally { setBusy(false) }
  }
  return <div className="max-w-4xl space-y-4">
    <h1 className="text-2xl font-semibold">{t('Settings')}</h1>
    <label className="flex items-center justify-between rounded-xl border bg-white p-5">{t('Language')}
      <select className="rounded-lg border p-2" value={language()} onChange={e => chooseLanguage(e.target.value)}>
        <option value="en">English</option><option value="hi">हिन्दी</option><option value="mr">मराठी</option>
      </select>
    </label>
    {error && <p role="alert" className="text-red-700">{t(error)}</p>}
    {admin && <section className="rounded-xl border bg-white p-5">
      <h2 className="mb-3 font-semibold">{t('Farmer plans')}</h2>
      {plans.map(row => <label key={row.id} className="flex flex-wrap items-center justify-between gap-2 border-t py-3">
        {row.name} · {row.mobile}
        <select disabled={busy} className="rounded-lg border p-2" value={row.plan}
          onChange={e => assign(row.id,e.target.value)}>
          <option value="FREE">{t('FREE')}</option><option value="UNLIMITED">{t('UNLIMITED')}</option>
        </select>
      </label>)}
    </section>}
    {farmer && scope && <section className="space-y-3 rounded-xl border bg-white p-5">
      <h2 className="font-semibold">{t('Plan')} · {t(scope.plan)} · {scope.pans.length} {t("Pens")}</h2>
      {scope.plan === 'FREE' && <p>{t('Free limits')}</p>}
      <p className="text-sm">{t('Trust warning')}</p>
      <button disabled={busy} onClick={setup} className="rounded-lg bg-green-800 px-4 py-2 text-white">
        {t(ready ? 'Refresh offline data' : 'Trust this device')}
      </button>
    </section>}
    {farmer && ready && <OfflineEntries/>}
  </div>
}
