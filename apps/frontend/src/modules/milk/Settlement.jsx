import { useCallback, useEffect, useState } from 'react'
import CommonModal from '../../components/modals/CommonModal'
import api from '../../core/services/api'
import { formError } from '../auth/formErrors'

const cash = n => Number(n).toLocaleString('en-IN', { style: 'currency', currency: 'INR' })
const input = 'mt-1 block w-full rounded-lg border p-2'
const newId = () => crypto.randomUUID?.() ?? Array.from(crypto.getRandomValues(new Uint8Array(16)), b => b.toString(16).padStart(2, '0')).join('')
const today = () => new Date().toLocaleDateString('sv-SE')

export default function Settlement({ records, animals, farms, admin = false, refreshKey }) {
  const [ledger, setLedger] = useState({ items: [], centers: [] })
  const [error, setError] = useState('')
  const [form, setForm] = useState(null)
  const [saving, setSaving] = useState(false)
  const [filter, setFilter] = useState('')
  const load = useCallback(async () => {
    try {
      const { data } = await api.get('/milk/ledger')
      setLedger(data)
      setError('')
    } catch (err) { setError(formError(err, 'Unable to refresh settlements.')) }
  }, [])
  useEffect(() => { load() }, [load, refreshKey, records])
  const rows = ledger.items.filter(row => !filter || row.center_id === filter)
  const centers = new Map(ledger.items.map(row => [row.center_id, row.customer_name]))
  const sum = key => rows.reduce((value, row) => value + Number(row[key]), 0)
  const used = new Map()
  for (const row of ledger.items) used.set(row.record_id, (used.get(row.record_id) || 0) + Number(row.total_quantity))
  const available = (records || []).map(record => ({
    ...record, remaining: (Number(record.total_quantity) - (used.get(record.id) || 0)).toFixed(2),
  })).filter(row => Number(row.remaining) > 0)
  const source = available.find(row => row.id === form?.record_id)
  const payment = form?.supply_id
  const start = (row) => {
    setError('')
    setForm(row ? { supply_id: row.id, amount: row.outstanding, payment_date: today(), submission_id: newId() }
      : { record_id: '', center_id: '', supply_date: today(), litres: '', rate: '', submission_id: newId() })
  }
  const change = event => {
    const { name, value } = event.target
    const record = name === 'record_id' && available.find(row => row.id === value)
    setForm({ ...form, [name]: value, ...(record ? { rate: record.milk_rate ?? '', litres: record.remaining } : {}) })
  }
  const submit = async event => {
    event.preventDefault()
    if (saving) return
    setSaving(true)
    try {
      await api.post(payment ? '/milk/receipts' : '/milk/supplies', form)
      setForm(null)
      setFilter('')
      await load()
    } catch (err) { setError(formError(err, 'Unable to save. Retry this form to avoid duplicates.')) }
    finally { setSaving(false) }
  }

  return (
    <section className="space-y-4 rounded-2xl border bg-white p-5 text-sm">
      <div className="flex flex-wrap items-center gap-3">
        <h2 className="mr-auto text-lg font-semibold">Milk center settlements</h2>
        <select aria-label="Filter center" className="rounded-lg border p-2" value={filter} onChange={e => setFilter(e.target.value)}>
          <option value="">All centers</option>
          {[...centers].map(([id, name]) => <option key={id} value={id}>{name}</option>)}
        </select>
        <button type="button" onClick={load} className="rounded-lg border p-2">Refresh balances</button>
        {!admin && <button disabled={!available.length || !ledger.centers.length} onClick={() => start(null)}
          className="rounded-lg bg-green-800 px-4 py-2 text-white disabled:opacity-50">Record supply</button>}
      </div>
      {!admin && !ledger.centers.length && <p>Ask Admin to add or activate a milk center.</p>}
      {!admin && !available.length && <p>No unsupplied production is available.</p>}
      {!form && error && <p role="alert" className="text-red-700">{error}</p>}
      <div className="grid grid-cols-2 gap-3 rounded-xl bg-green-50 p-4 lg:grid-cols-4">
        {[['Supplied', sum('total_quantity').toFixed(2) + ' L'], ['Sales income', cash(sum('milk_value'))],
          ['Received', cash(sum('paid'))], ['Outstanding', cash(sum('outstanding'))]].map(([title, value]) =>
          <div key={title}>{title}<strong className="block text-lg">{value}</strong></div>)}
      </div>
      {rows.length > 0 && <div className="overflow-x-auto"><table className="w-full whitespace-nowrap text-left">
        <thead><tr>{['Date', 'Center', 'Farm / animal', 'Litres', 'Rate', 'Sale', 'Receipts', 'Balance', 'Status'].map(key =>
          <th key={key} className="p-2">{key}</th>)}</tr></thead>
        <tbody>{rows.map(row => <tr key={row.id} className="border-t">
          <td className="p-2">{row.record_date}</td><td className="p-2">{row.customer_name}</td>
          <td className="p-2">{admin && <p>{row.farmer_name}</p>}{row.farm_name} / {row.animal_tag}</td>
          <td className="p-2">{row.total_quantity}</td><td className="p-2">{cash(row.milk_rate)}</td>
          <td className="p-2">{cash(row.milk_value)}</td>
          <td className="p-2"><details><summary>{cash(row.paid)}</summary>{row.payments.map(r => <p key={r.id}>{r.date} {cash(r.amount)}</p>)}</details></td>
          <td className="p-2">{cash(row.outstanding)}</td><td className="p-2"><span>{Number(row.outstanding) ? (Number(row.paid) ? 'Partial' : 'Unpaid') : 'Paid'}</span>
            {!admin && Number(row.outstanding) > 0 && <button className="ml-2 text-green-800 underline" onClick={() => start(row)}>Add payment</button>}</td>
        </tr>)}</tbody>
      </table></div>}
      {form && <CommonModal isOpen title={payment ? 'Add payment' : 'Record supply'} onClose={() => !saving && setForm(null)}>
        <form className="grid gap-4" onSubmit={submit}>
          {payment ? <>
            <label>Payment date<input required type="date" className={input} name="payment_date" value={form.payment_date} onChange={change} /></label>
            <label>Amount received<input required type="number" min="0.01" step="0.01" className={input} name="amount" value={form.amount} onChange={change} /></label>
          </> : <>
            <label>Production entry<select required className={input} name="record_id" value={form.record_id} onChange={change}>
              <option value="">Choose production</option>
              {available.map(row => <option key={row.id} value={row.id}>{row.record_date} / {farms.find(f => f.id === row.farm_id)?.name} / {animals.find(a => a.id === row.animal_id)?.tag_number} / {row.remaining} L left / {row.id.slice(0, 8)}</option>)}
            </select></label>
            <label>Milk center<select required className={input} name="center_id" value={form.center_id} onChange={change}>
              <option value="">Choose center</option>
              {ledger.centers.map(c => <option key={c.id} value={c.id}>{c.name} {c.code}</option>)}
            </select></label>
            <label>Supply date<input required min={source?.record_date} type="date" name="supply_date" className={input} value={form.supply_date} onChange={change} /></label>
            <label>Litres supplied<input required type="number" min="0.01" step="0.01" max={source?.remaining} name="litres" className={input} value={form.litres} onChange={change} /></label>
            <label>Sale rate per litre<input required type="number" min="0" step="0.01" name="rate" className={input} value={form.rate} onChange={change} /></label>
            <p>Sale amount {cash(form.litres * form.rate)}</p>
          </>}
          {error && <p role="alert" className="text-red-700">{error}</p>}
          <button disabled={saving} className="rounded-lg bg-green-800 p-3 text-white">{payment ? 'Save payment' : 'Save supply'}</button>
        </form>
      </CommonModal>}
    </section>
  )
}
