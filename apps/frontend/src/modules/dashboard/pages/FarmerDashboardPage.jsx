
import { useEffect, useState } from 'react'
import { Users, Milk, Droplet, Wallet, Plus, Activity, Stethoscope, RefreshCw, AlertCircle, HeartPulse, FileText,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import api from '../../../core/services/api.js'
import StatCard from '../../../components/common/StatCard.jsx'
import { getFarms } from "../../farms/farms.service"
import { getMilkLedger } from "../../milk/milk.service"
import { t } from '../../access/language'
import RoutePath from '../../../core/constants/routes.constant.js'

function FarmerDashboardPage() {
  const [dashboard, setDashboard] = useState(null)
  const [summary, setSummary] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const fetchDashboard = async () => {
    try {
      setLoading(true)
      setError('')
      const [response, farms, ledger] = await Promise.allSettled([
        api.get('/dashboard/farmer'), getFarms(), getMilkLedger(),
      ])
      if (response.status === 'rejected') throw response.reason
      setDashboard(response.value.data)
      const transactions = ledger.status === 'fulfilled' ? ledger.value.data.items : null
      setSummary({
        farms: farms.status === 'fulfilled' ? farms.value.data.items.length : null,
        sales: transactions?.reduce((sum, row) => sum + Number(row.milk_value), 0),
        outstanding: transactions?.reduce((sum, row) => sum + Number(row.outstanding), 0),
      })
    } catch (err) {
      console.error('Dashboard API error:', err)
      setError(err.response?.data?.detail || 'Dashboard data load failed.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchDashboard()
  }, [])

  const currency = value => value == null ? '-' : new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' }).format(value)
  const cards = [
    { title: 'Total Farms', value: summary?.farms ?? '-', subtitle: 'Your registered farms', icon: Users },
    { title: 'Milk Sales', value: currency(summary?.sales), subtitle: 'All recorded supplies', icon: Milk },
    { title: 'Outstanding Payments', value: currency(summary?.outstanding), subtitle: 'Unpaid milk supplies', icon: Wallet },
    { title: 'Total Animals', value: dashboard?.total_animals ?? 0, subtitle: 'Registered animals', icon: Users },
    { title: 'Milking Animals', value: dashboard?.milking_animals ?? 0, subtitle: 'Producing milk', icon: Milk },
    { title: "Today's Milk", value: `${dashboard?.today_milk ?? 0} L`, subtitle: 'Milk produced today', icon: Droplet },
    { title: 'Monthly Revenue', value: `₹${Number(dashboard?.monthly_revenue ?? 0).toLocaleString('en-IN')}`, subtitle: 'Milk supply and animal sales', icon: Wallet },
  ]

  if (loading) {
    return (
      <div className="flex min-h-64 items-center justify-center gap-3">
        <RefreshCw className="animate-spin text-green-700" />
        Loading dashboard...
      </div>
    )
  }

  if (error) {
    return (
      <div className="m-6 rounded-xl border border-red-200 bg-white p-6">
        <p className="flex items-center gap-2 text-red-600">
          <AlertCircle size={22} /> {error}
        </p>
        <button onClick={fetchDashboard} className="mt-4 rounded-lg bg-green-700 px-4 py-2 text-white">
          Try Again
        </button>
      </div>
    )
  }

  return (
    <div className="min-w-0 space-y-4">
      <header className="dairy-hero grid items-center gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,19rem)]">
        <div className="min-w-0">
          <p className="mb-2 text-sm font-semibold text-green-100">{t('Farmer Dashboard')}</p>
          <h1 className="font-semibold">{t('Namaste')}, {dashboard?.farmer_name || t('Farmer')}!</h1>
          <button type="button" onClick={fetchDashboard} className="mt-4 inline-flex min-h-11 items-center gap-2 rounded-lg bg-white px-4 py-2 text-sm font-semibold text-[#1b4332]">
            <RefreshCw size={16} aria-hidden="true" /> {t('Refresh')}
          </button>
        </div>
        <img src="/Img/Farm%201.jpg" alt="" width="640" height="384" decoding="async" className="dairy-farm-photo hidden lg:block" />
      </header>

        <div className="dairy-metric">
          <h3 className="text-lg font-semibold">{t("Quick Actions")}</h3>
          <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-6">
            <QuickAction icon={Plus} label="Add Animal" to={RoutePath.FARMER_ANIMALS} />
            <QuickAction icon={Droplet} label="Record Milk" to={RoutePath.FARMER_MILK_PRODUCTION} />
            <QuickAction icon={Activity} label="Log Feed" to={RoutePath.FARMER_FEED_MANAGEMENT} />
            <QuickAction icon={Stethoscope} label="Request Doctor" to={RoutePath.FARMER_DOCTORS} />
            <QuickAction icon={HeartPulse} label="Record Health Information" to={RoutePath.FARMER_HEALTH_RECORDS} />
            <QuickAction icon={FileText} label="View Reports" to={RoutePath.FARMER_REPORTS} />
          </div>
        </div>
      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {cards.map((card) => <StatCard key={card.title} {...card} title={t(card.title)} subtitle={t(card.subtitle)} />)}
      </section>

      <section className="grid min-w-0 grid-cols-1 gap-4">
        <div className="dairy-metric">
          <h3 className="text-lg font-semibold">{t("Milk Production (Last 7 Days)")}</h3>

          {dashboard?.weekly_milk?.length > 0 ? (
            <div className="mt-4 flex h-48 items-end justify-around gap-1 sm:h-64 sm:gap-3">
              {dashboard.weekly_milk.map((item) => {
                const max = Math.max(
                  ...dashboard.weekly_milk.map((day) => Number(day.quantity || 0)),
                  1
                )
                const quantity = Number(item.quantity || 0)

                return (
                  <div key={item.date} className="flex h-full min-w-0 flex-1 flex-col items-center justify-end">
                    <span className="mb-2 text-xs text-gray-600">{quantity} L</span>
                    <div className="flex h-4/5 w-full items-end justify-center">
                      <div
                        title={`${item.date}: ${quantity} L`}
                        className="w-full max-w-12 rounded-t-md bg-primary hover:bg-[#1b4332]"
                        style={{ height: `${(quantity / max) * 100}%` }}
                      />
                    </div>
                    <span className="mt-2 text-xs text-gray-500">{item.day}</span>
                  </div>
                )
              })}
            </div>
          ) : (
            <p className="py-16 text-center text-sm text-gray-500">
              No milk production records available.
            </p>
          )}
        </div>
        
      </section>

      <section className="rounded-xl border bg-white p-5">
        <h3 className="text-lg font-semibold">{t("Recent Health Alerts")}</h3>
        {dashboard?.health_alerts?.length > 0 ? (
          <div className="mt-4 space-y-3">
            {dashboard.health_alerts.map((alert) => (
              <div key={alert.id} className="rounded-lg border border-orange-200 bg-orange-50 p-3 text-sm">
                <p className="font-medium">
                  {alert.animal_tag ? `${alert.animal_tag}: ` : ''}{alert.message}
                </p>
                {alert.visit_date && (
                  <p className="mt-1 text-xs text-gray-500">Date: {alert.visit_date}</p>
                )}
              </div>
            ))}
          </div>
        ) : (
          <p className="mt-4 rounded-lg bg-green-50 p-4 text-sm text-green-800">
            No recent health alerts available.
          </p>
        )}
      </section>
    </div>
  )
}

function QuickAction({ icon: Icon, label, to }) {
  return (
    <Link to={to} className="flex min-h-24 flex-col items-center justify-center gap-3 rounded-xl border p-3 text-center hover:border-green-300 hover:bg-green-50">
      <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-green-100 text-green-800">
        <Icon size={20} />
      </span>
      <span className="text-sm font-medium text-gray-700">{t(label)}</span>
    </Link>
  )
}

export default FarmerDashboardPage
