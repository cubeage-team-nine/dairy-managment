import api from '../../../core/services/api'
import { getFarms } from '../../farms/farms.service'
import { formError } from '../../auth/formErrors'
import { Link } from 'react-router-dom'
import RoutePath from '../../../core/constants/routes.constant'
import { useCallback, useEffect, useMemo, useState } from 'react'
import { CalendarDays, Database, Plus, Search, TrendingDown, TrendingUp, Wallet } from 'lucide-react'
import StatCard from '../../../components/common/StatCard'
import CommonModal from '../../../components/modals/CommonModal'
import CommonTable from '../../../components/tables/CommonTable'
import TableEmptyState from '../../../components/tables/TableEmptyState'
import TablePagination from '../../../components/tables/TablePagination'
import { getAnimals } from '../../animals/animals.service'
import { getMilkLedger } from '../../milk/milk.service'
import { createExpense, getExpenses, getMilkIncomeSummary } from '../finance.service'

const categories = ['Labor', 'Animal Feed', 'Medicines', 'Veterinary Services', 'Animal Purchase', 'Equipment', 'Transportation', 'Farm Maintenance', 'Other']
const normalizeCategory = (value) => ({ Medicine: 'Medicines', 'Other Expenses': 'Other' }[value] || value)
const paymentMethods = ['Cash', 'UPI', 'Bank Transfer', 'Card', 'Other']
const blank = () => ({ submission_id: crypto.randomUUID(), farm_id: '', title: '', category: 'Animal Feed', amount: '', expense_date: new Date().toISOString().slice(0, 10), animal_id: '', description: '', payment_method: 'Cash' })
const money = amount => Number(amount || 0).toLocaleString('en-IN',{style:'currency',currency:'INR'})
const list = (response) => response?.data?.items ?? response?.data ?? []
const errorText = e => formError(e,'Unable to load financial records.')
const input = 'w-full rounded-lg border p-2.5 text-sm outline-none focus:border-emerald-500'
const PAGE_SIZE = 10

export default function FinanceManagement() {
  const [milkRecords, setMilkRecords] = useState([])
  const [summary, setSummary] = useState(null)
  const [expenses, setExpenses] = useState([])
  const [animals, setAnimals] = useState([])
  const [search, setSearch] = useState('')
  const [category, setCategory] = useState('All')
  const [fromDate, setFromDate] = useState('')
  const [toDate, setToDate] = useState('')
  const [page, setPage] = useState(1)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [modal, setModal] = useState(false)
  const [reversing, setReversing] = useState(null)
  const [farms, setFarms] = useState([])
  const [results, setResults] = useState(null)
  const [form, setForm] = useState(blank)
  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [milkResponse, summaryResponse, expenseResponse, animalResponse, farmResponse, profit] = await Promise.all([
        getMilkLedger(), getMilkIncomeSummary(), getExpenses(), getAnimals(), getFarms(),
        api.get('/farmer/reports', {params:{kind:'Profit and Loss',start:'0001-01-01',end:new Date().toLocaleDateString('sv-SE')}}),
      ])
      setMilkRecords(list(milkResponse))
      setSummary(summaryResponse.data)
      setFarms(list(farmResponse))
      setResults(profit.data)
      setExpenses(list(expenseResponse))
      setAnimals(list(animalResponse))
    } catch (loadError) {
      setError(errorText(loadError))
    } finally {
      setLoading(false)
    }
  }, [])
  useEffect(() => { load() }, [load])

  const income = Number(summary?.total_milk_value ?? 0)
  const monthIncome = Number(summary?.current_month_milk_value ?? 0)
  const totalExpenses = results?.totals.expense
  const sales = results?.rows.filter(row => row.source === 'Animal sale') || []
  const filteredExpenses = useMemo(() => expenses.filter((expense) => {
    const text = [expense.title, expense.category, expense.description, expense.payment_method, expense.animal_tag].join(' ').toLowerCase()
    return text.includes(search.toLowerCase()) && (category === 'All' || normalizeCategory(expense.category) === category) &&
      (!fromDate || expense.expense_date >= fromDate) && (!toDate || expense.expense_date <= toDate)
  }), [expenses, search, category, fromDate, toDate])
  const pageRows = filteredExpenses.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE).map((expense) => ({ ...expense, category: normalizeCategory(expense.category) }))

  const openAdd = () => { setForm(blank()); setError(''); setNotice(''); setModal(true) }
  const change = (event) => setForm((current) => ({ ...current, [event.target.name]: event.target.value }))
  const saveExpense = async (event) => {
    event.preventDefault()
    setSaving(true); setError(''); setNotice('')
    const payload = { ...form, farm_id: form.farm_id || null, animal_id: form.animal_id || null, description: form.description.trim() || null, payment_method: form.payment_method || null }
    try {
      await createExpense(payload)
      setModal(false)
      setNotice('Expense saved.')
      await load()
    } catch (saveError) {
      setError(errorText(saveError))
    } finally {
      setSaving(false)
    }
  }
  const reverse = async event => {
    event.preventDefault()
    setSaving(true); setError('')
    try {
      await api.post('/finance/expenses/' + reversing.id + '/reverse', Object.fromEntries(new FormData(event.currentTarget)))
      setReversing(null); setNotice('Reversal recorded. Original retained.'); await load()
    } catch (e) { setError(errorText(e)) }
    finally { setSaving(false) }
  }
  const expenseColumns = [
    { key: 'expense_date', label: 'DATE' },
    { key: 'title', label: 'EXPENSE', render: (expense) => <>{expense.title}<p className="text-xs text-slate-500">{expense.description || '—'}</p></> },
    { key: 'category', label: 'CATEGORY' },
    { key: 'animal_tag', label: 'ANIMAL', render: (expense) => expense.animal_tag || farms.find(farm=>farm.id===expense.farm_id)?.name || 'Unallocated' },
    { key: 'payment_method', label: 'PAYMENT' },
    { key: 'amount', label: 'AMOUNT', render: (expense) => <span className="font-semibold text-rose-700">{money(expense.amount)}</span> },
    { key: 'actions', label: 'CORRECTION', render: r => r.reversal_date
      ? <span>Reversed {r.reversal_date} / {r.reversal_reason}</span>
      : <button className="text-red-700 underline" onClick={()=>{setReversing(r);setError('')}}>Reverse</button> },
  ]
  const incomeRows = milkRecords.map((record) => ({
    ...record,
  }))
  const incomeColumns = [
    { key: 'record_date', label: 'DATE' },
    { key: 'animal_tag', label: 'ANIMAL', render: (row) => row.animal_tag },
    { key: 'customer_name', label: 'DAIRY / CUSTOMER', render: (row) => row.customer_name || '—' },
    { key: 'total_quantity', label: 'QUANTITY', render: (row) => row.total_quantity == null ? '—' : `${row.total_quantity} L` },
    { key: 'milk_rate', label: 'RATE / LITRE', render: (row) => row.milk_rate == null ? '—' : money(row.milk_rate) },
    { key: 'milk_value', label: 'TOTAL AMOUNT', render: (row) => <span className="font-semibold text-emerald-700">{money(row.milk_value)}</span> },
    { key: 'outstanding', label: 'OUTSTANDING', render: (row) => money(row.outstanding) || '—' },
  ]

  return <main className="min-h-screen bg-slate-50 p-4 text-slate-800 md:p-7">
    <header className="mb-6 flex flex-wrap items-center justify-between gap-4">
      <div><h1 className="text-3xl font-bold">Finance Management</h1><p className="mt-2 text-sm text-slate-500">All-time balances through today. Use Reports for a filtered P&L.</p></div>
      <div className="flex flex-wrap gap-2"><Link to={RoutePath.FARMER_MILK_PRODUCTION} className="flex items-center gap-2 rounded-lg bg-emerald-700 px-4 py-3 text-white hover:bg-emerald-800"><Plus size={16}/>Record milk supply</Link><button type="button" onClick={openAdd} className="flex items-center gap-2 rounded-lg bg-rose-700 px-4 py-3 text-white hover:bg-rose-800"><Plus size={16}/>Add Expense</button></div>
    </header>
    {error && <div role="alert" className="mb-4 rounded-lg bg-red-50 p-3 text-sm text-red-700"><p>{error}</p><button type="button" onClick={load} className="mt-2 underline">Try again</button></div>}
    {notice && <p role="status" className="mb-4 rounded-lg bg-green-50 p-3 text-sm text-green-700">{notice}</p>}
    <div className="mb-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <StatCard title="Total Milk Income" value={money(income)} subtitle="Center sales" icon={TrendingUp}/>
      <StatCard title="This Month" value={money(monthIncome)} subtitle={summary?.month_start ? `Since ${summary.month_start}` : 'Current month milk value'} icon={Wallet}/>
      <StatCard title="Operating Expenses" value={money(totalExpenses)} subtitle={`${expenses.length} saved expenses`} icon={TrendingDown}/>
      <StatCard title={Number(results?.totals.unclassified) ? "Provisional P&L" : "Net P&L"} value={results ? money(results.totals.net) : "..."} subtitle="Milk and animal sales less operating costs" icon={Database}/>
    </div>
    <div className="mb-6 grid gap-5 md:grid-cols-2">
      <section className="rounded-xl border bg-white p-5"><h2 className="mb-3 font-bold">Milk Income</h2><p className="text-2xl font-semibold text-emerald-700">{money(income)}</p><p className="mt-2 text-sm text-slate-500">Recognized once when milk is supplied to a center.</p></section>
      <section className="rounded-xl border bg-white p-5"><h2 className="mb-3 font-bold">Expenses</h2><p className="text-2xl font-semibold text-rose-700">{money(totalExpenses)}</p><p className="mt-2 text-sm text-slate-500">Operating expenses less posted reversals. Animal purchases and equipment pending classification / {money(results?.totals.unclassified)}.</p></section>
    </div>
    <section className="mb-6 rounded-xl border bg-white p-5">
      <div className="flex justify-between"><h2 className="font-bold">Animal sales</h2><Link className="text-green-800 underline" to={RoutePath.FARMER_REPORTS+'?profit=1'}>View P&amp;L report</Link></div>
      {sales.length ? sales.map(row=><p key={row.reference} className="mt-2 text-sm">{row.date} / {row.farm} / {row.animal} / {money(row.income)}</p>) : <p>No confirmed animal sales.</p>}
    </section>
    <CommonModal isOpen={!!reversing} title="Reverse expense" onClose={()=>!saving && setReversing(null)}>
      {reversing && <form className="space-y-4" onSubmit={reverse}>
        <p>{reversing.title} / {money(reversing.amount)}</p>
        <label className="block">Reversal date<input name="reversal_date" type="date" required min={reversing.expense_date} className={input}/></label>
        <label className="block">Reason<input name="reversal_reason" maxLength={500} required className={input}/></label>
        {error && <p role="alert">{error}</p>}
        <button disabled={saving} className="rounded-lg bg-red-700 p-3 text-white">Confirm reversal</button>
      </form>}
    </CommonModal>
    <section className="mb-6 overflow-hidden rounded-xl border bg-white">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b p-5"><h2 className="font-bold">Farm Expenses</h2><div className="flex flex-wrap gap-2">
        <div className="relative"><Search size={16} className="absolute left-3 top-2.5 text-slate-400"/><input value={search} onChange={(event) => { setSearch(event.target.value); setPage(1) }} placeholder="Search expenses..." className="w-44 rounded-lg border py-2 pl-9 pr-3 text-sm"/></div>
        <select value={category} onChange={(event) => { setCategory(event.target.value); setPage(1) }} className="rounded-lg border p-2 text-sm"><option>All</option>{categories.map((item) => <option key={item}>{item}</option>)}</select>
        <label className="flex items-center gap-1 text-xs text-slate-500"><CalendarDays size={14}/>From<input type="date" value={fromDate} onChange={(event) => { setFromDate(event.target.value); setPage(1) }} className="rounded border p-1.5"/></label>
        <label className="flex items-center gap-1 text-xs text-slate-500">To<input type="date" value={toDate} onChange={(event) => { setToDate(event.target.value); setPage(1) }} className="rounded border p-1.5"/></label>
      </div></div>
      <div className="p-4">{loading ? <p className="py-6 text-sm text-slate-500">Loading expenses…</p> : pageRows.length ? <CommonTable columns={expenseColumns} data={pageRows}/> : <TableEmptyState message="No expenses match your filters."/>}
        {!loading && <div className="mt-4 border-t pt-4"><TablePagination page={page} pageSize={PAGE_SIZE} total={filteredExpenses.length} onPageChange={setPage}/></div>}
      </div>
    </section>
    <section className="overflow-hidden rounded-xl border bg-white"><div className="border-b p-5"><h2 className="font-bold">Milk Income</h2></div><div className="p-4">{loading ? <p className="py-6 text-sm text-slate-500">Loading milk income…</p> : incomeRows.length ? <CommonTable columns={incomeColumns} data={incomeRows}/> : <TableEmptyState message="No milk income records found. Record a milk supply to see income."/>}</div></section>
    <CommonModal isOpen={modal} onClose={() => { if (!saving) setModal(false) }} title="Add Expense">
      <form onSubmit={saveExpense} className="grid gap-4 sm:grid-cols-2">
        <label className="text-sm font-medium sm:col-span-2">Expense Title<input required maxLength={150} value={form.title} name="title" onChange={change} className={input} placeholder="e.g. Cattle feed purchase"/></label>
        <label className="text-sm font-medium">Category<select required value={form.category} name="category" onChange={change} className={input}>{categories.map((item) => <option key={item}>{item}</option>)}</select></label>
        <label className="text-sm font-medium">Amount<input required min="0.01" step="0.01" type="number" value={form.amount} name="amount" onChange={change} className={input}/></label>
        <label className="text-sm font-medium">Expense Date<input required type="date" value={form.expense_date} name="expense_date" onChange={change} className={input}/></label>
        <label className="text-sm font-medium">Farm<select name="farm_id" required={!form.animal_id} value={form.farm_id} onChange={change} className={input}><option value="">Use selected animal's farm</option>{farms.map(r=><option key={r.id} value={r.id}>{r.name}</option>)}</select></label>
        <label className="text-sm font-medium">Animal (optional)<select value={form.animal_id} name="animal_id" onChange={change} className={input}><option value="">Farm-wide expense</option>{animals.map((animal) => <option disabled={['SOLD', 'DECEASED'].includes(animal.status)} key={animal.id} value={animal.id}>{animal.tag_number} · {animal.animal_type}</option>)}</select></label>
        <label className="text-sm font-medium">Payment Method<select value={form.payment_method} name="payment_method" onChange={change} className={input}>{paymentMethods.map((item) => <option key={item}>{item}</option>)}</select></label>
        <label className="text-sm font-medium sm:col-span-2">Description / Notes<textarea rows={3} value={form.description} name="description" onChange={change} className={input}/></label>
        {error && <p role="alert" className="rounded bg-red-50 p-2 text-sm text-red-700 sm:col-span-2">{error}</p>}
        <div className="flex justify-end gap-2 border-t pt-3 sm:col-span-2"><button type="button" disabled={saving} onClick={() => setModal(false)} className="rounded-lg border px-4 py-2 text-sm">Cancel</button><button disabled={saving} className="rounded-lg bg-rose-700 px-4 py-2 text-sm text-white disabled:opacity-60">{saving ? 'Saving…' : 'Save Expense'}</button></div>
      </form>
    </CommonModal>

  </main>
}
