import { t } from '../../access/language'
import api from '../../../core/services/api'
import { useEffect, useState } from 'react'
import { Droplets, HeartPulse, Wallet, Heart, Activity, Search, Download, FileText, Milk } from 'lucide-react'
import StatCard from '../../../components/common/StatCard'
import { formError } from '../../auth/formErrors'

const types = [
  { name: 'Animal Summary', icon: Milk },
  { name: 'Milk Yield', icon: Droplets },
  { name: 'Health Summary', icon: HeartPulse },
  { name: 'Breeding Records', icon: Heart },
  { name: 'Mastitis Records', icon: Activity },
  { name: 'Feed Audit', icon: Activity },
  { name: 'Profit and Loss', icon: Wallet },
  { name: 'Financial Log', icon: Wallet },
]
const periods = ['Today', 'This Week', 'This Month', 'Custom', 'Last 7 Days', 'Last 30 Days', 'Last 3 Months', 'Last 6 Months', 'This Year']
const groups = ['Detail','Date','Category','Month']
const label = key => key.replaceAll('_',' ').replace(/\b[a-z]/g, c => c.toUpperCase())
const input = 'mt-1 block w-full rounded-lg border p-2 text-sm'
const safeCSV = raw => {
  const text = String(raw ?? '')
  const protect = /^[\s]*[=+@-]/.test(text) && !Number.isFinite(Number(text))
  return '"' + (protect ? "'" : '') + text.replaceAll('"','""') + '"'
}

export default function ReportsManagement() {
  const [type, setType] = useState(() => new URLSearchParams(window.location.search).has('profit') ? 'Profit and Loss' : 'Milk Yield')
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  const [period, setPeriod] = useState('Last 30 Days')
  const [group, setGroup] = useState('Detail')
  const [search, setSearch] = useState('')
  const [history, setHistory] = useState([])
  const [filters,setFilters] = useState({})
  const [response,setResponse] = useState(null)
  const [error,setError] = useState('')
  const [saving,setSaving] = useState(false)
  const [retry,setRetry] = useState(0)
  const report = {title:type,dateField:type !== 'Animal Summary'}
  const now = new Date()
  const since = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  if (period === 'This Week') since.setDate(since.getDate() - (since.getDay()+6)%7)
  if (period === 'This Year') since.setMonth(0, 1)
  if (period === 'This Month') since.setDate(1)
  const days = { 'Last 7 Days': 7, 'Last 30 Days': 30, 'Last 3 Months': 90, 'Last 6 Months': 180 }[period]
  if (days) since.setDate(since.getDate() - days + 1)
  const localDay = d => [d.getFullYear(), String(d.getMonth()+1).padStart(2,'0'), String(d.getDate()).padStart(2,'0')].join('-')
  const from = period === 'Custom' ? start : localDay(since)
  const to = period === 'Custom' ? end : localDay(now)
  const invalid = report.dateField && (!from || !to || from > to)
  const range = report.dateField ? (invalid ? 'Choose a valid date range' : from + ' to ' + to) : 'Current census'
  const query = new URLSearchParams({kind:type, group, search, ...filters})
  if (report.dateField) { query.set('start',from); query.set('end',to) }
  const path = '/farmer/reports?' + query.toString()

  useEffect(() => {
    if (invalid) return
    let active = true
    setError('')
    const timer = setTimeout(async () => {
      try {
        const {data} = await api.get(path)
        if (active) setResponse({ ...data, path })
      } catch (e) { if (active) setError(formError(e,'Unable to load report.')) }
    },150)
    return () => { active=false; clearTimeout(timer) }
  },[path,invalid,retry])

  const result = response?.path === path && !invalid ? response : null
  const loading = !result && !error && !invalid
  const display = result?.rows || []
  const displayColumns = (result?.columns || []).map(key => ({key,label:label(key)}))
  const summaryCards = Object.entries(result?.totals || {}).map(([k,v])=>({
    title:label(k), icon:['net','expense','income'].includes(k)?Wallet:Activity,
    value: ['unclassified','income','expense','net','milk_value','paid','outstanding'].includes(k) ? 'INR '+Number(v).toFixed(2) : v
  }))
  const months = Object.entries(result?.monthly || {})
  const peak = months.reduce((max, [,v])=>Math.max(max,Math.abs(Number(v))),1)
  const options = response?.options || {}
  const select = (key,title,items=[]) => <label className="block text-sm">{title}
    <select className={input} value={filters[key] || ''} onChange={e=>{
      const next={...filters}
      if (key==='farm_id') delete next.pan_id
      if (e.target.value) next[key]=e.target.value
      else delete next[key]
      setFilters(next)
    }}><option value="">All</option>{items.map(r=><option key={r.id} value={r.id}>{r.name}</option>)}</select></label>

  const exportFile = async format => {
    setSaving(true); setError('')
    try {
      const rows = [displayColumns.map(c=>c.label), ...display.map(row=>displayColumns.map(c=>row[c.key]))]
      const blob = format==='csv' ? new Blob([rows.map(row=>row.map(safeCSV).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'})
        : (await api.get(path+'&output='+format,{responseType:'blob'})).data
      const url = URL.createObjectURL(blob)
      const name = type.replaceAll(' ','_')+'.'+format
      Object.assign(document.createElement('a'),{href:url,download:name}).click()
      setTimeout(()=>URL.revokeObjectURL(url),1000)
      setHistory(items=>[name+' / '+range,...items].slice(0,5))
    } catch { setError('Download failed. Refresh and retry.') }
    finally { setSaving(false) }
  }
  const renderTable = (tiny = false) => (
    <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: tiny ? 10 : 12, textAlign: 'left' }}>
      <thead style={{ background: tiny ? '#1b6028' : '#faf9f6', color: tiny ? '#fff' : 'inherit' }}>
        <tr>{tiny && <th style={{ padding: '6px 8px' }}>#</th>}{displayColumns.map((column) => <th key={column.key} style={{ padding: '6px 8px', borderBottom: '1px solid #d7e7d5' }}>{column.label}</th>)}</tr>
      </thead>
      <tbody>
        {display.map((row, index) => <tr key={`${row.id ?? row.group ?? 'record'}-${index}`} style={{ background: tiny && index % 2 ? '#f5faf2' : 'transparent' }}>
          {tiny && <td style={{ padding: '6px 8px', borderBottom: '1px solid #d7e7d5' }}>{index + 1}</td>}
          {displayColumns.map((column) => <td key={column.key} style={{ padding: '6px 8px', borderBottom: '1px solid #d7e7d5' }}>{row[column.key] != null ? String(row[column.key]) : '—'}</td>)}
        </tr>)}
        {!display.length && <tr><td colSpan={displayColumns.length + (tiny ? 1 : 0)} style={{ padding: 24, textAlign: 'center' }}>{loading ? 'Loading records…' : 'No records found.'}</td></tr>}
      </tbody>
    </table>
  )

  return (
    <main className="min-h-screen bg-[#faf9f6] text-slate-800">
      <style>{`@media print {@page{size:A4 portrait;margin:12mm}.no-print{display:none!important}.pdf-report{display:block!important}body{background:white!important;-webkit-print-color-adjust:exact;print-color-adjust:exact}}.pdf-report{display:none}`}</style>
      <div className="no-print">
        <header className="flex flex-wrap justify-between gap-4 border-b bg-white p-5">
          <h1 className="text-xl font-bold">Report Generation & Analytics</h1>
          <div className="flex items-center gap-2 rounded-lg border px-3"><Search size={16} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search records..." className="w-40 py-2 text-sm outline-none" /></div>
        </header>
        {error && <p role="alert" className="mx-5 mt-4 rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
        <div className="space-y-4 p-3 md:p-4">
          <section><h2 className="mb-3 text-sm font-semibold">Select Report Type</h2><div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-4">
            {types.map(({ name, icon: Icon }) => <button key={name} type="button" onClick={() => { setType(name); setSearch(''); setGroup(groups[0]) }} className={`flex items-center gap-2 rounded-xl border p-3 text-sm ${type === name ? 'bg-[#2d6b52] text-white' : 'bg-white hover:border-emerald-500'}`}><Icon size={17} />{name}</button>)}
          </div></section>
          <div className="grid items-start gap-5 lg:grid-cols-[0.8fr_1.5fr]">
            <aside className="space-y-4 rounded-2xl border bg-white p-5">
              <h2 className="font-bold">Filter Variables</h2>
              {report.dateField && <><label className="block text-sm" htmlFor="reportPeriod">Time Frame</label>
              <select id="reportPeriod" value={period} onChange={(event) => setPeriod(event.target.value)} className="w-full rounded-lg border p-3 text-sm">{periods.map((value) => <option key={value}>{value}</option>)}</select>
              {period === 'Custom' && <div className="grid gap-2 text-sm">
                <label>From<input className="block w-full rounded-lg border p-2" type="date" value={start} onChange={e => setStart(e.target.value)}/></label>
                <label>To<input className="block w-full rounded-lg border p-2" type="date" value={end} onChange={e => setEnd(e.target.value)}/></label>
              </div>}</>}
              <label className="block text-sm">Group By</label>
              <select value={group} onChange={(event) => setGroup(event.target.value)} className="w-full rounded-lg border p-3 text-sm">{groups.filter(value => report.dateField || ['Detail','Category'].includes(value)).map((value) => <option key={value}>{value}</option>)}</select>
              {select('farm_id','Farm',options.farms)}
              {select('species','Species',[{id:'COW',name:'Cow'},{id:'BUFFALO',name:'Buffalo'}])}
              {select('pan_id',t('Pen'),options.pans?.filter(r=>!filters.farm_id || r.farm_id===filters.farm_id))}
              {select('animal_id','Animal',options.animals)}
              <button className="text-sm text-green-800 underline" onClick={()=>{setResponse(null);setRetry(n=>n+1)}}>Refresh report</button>
              <hr />
              <h3 className="font-semibold">Recent Downloads</h3>
              {history.length ? history.map((item, index) => <div key={`${item}-${index}`} className="flex items-center gap-2 text-xs"><FileText size={15} className="text-emerald-700" /><span className="flex-1">{item}</span></div>) : <p className="text-xs text-gray-500">No reports downloaded this session.</p>}
              {type === 'Financial Log' && <p className="text-xs text-amber-700">Milk sales by supply date. Open Profit and Loss for animal sales and expenses.</p>}
            </aside>
            <section className="overflow-hidden rounded-2xl border bg-white">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b p-5"><div><h2 className="font-bold">{report.title}</h2><p className="text-xs text-slate-500">{result?.scope || range}</p></div>
                <div className="flex flex-wrap gap-2">
                  {['csv','pdf','xlsx'].map(ext=><button key={ext} type="button" disabled={!result || saving || !!error} onClick={()=>exportFile(ext)} className="flex items-center gap-1 rounded-lg border px-3 py-2 text-sm disabled:opacity-50"><Download size={14}/>{ext==='xlsx'?'Excel':ext.toUpperCase()}</button>)}
                  <button disabled={!result} className="rounded-lg bg-green-800 px-3 text-sm text-white" onClick={()=>window.print()}>Print</button>
                </div></div>
              {saving && <p role="status" className="p-3">Preparing download...</p>}
              {type === 'Profit and Loss' && <p className="px-5 pt-4 text-sm">Amounts in INR. Shared costs are included only at farm level. Animal purchases and equipment remain unclassified pending review. Choose Month to compare periods.</p>}
              <div className="grid gap-3 p-5 sm:grid-cols-3">{summaryCards.map((card) => <StatCard key={card.title} {...card} />)}</div>
              {months.length > 0 && <div className="space-y-2 px-5 pb-3">
                <h3 className="text-sm font-medium">Monthly net (INR)</h3>
                {months.map(([month,net])=><div key={month} className="flex items-center gap-3 text-xs">
                  <span>{month}</span><div className="flex-1 rounded bg-gray-100"><div className={Number(net)<0?'h-3 rounded bg-rose-600':'h-3 rounded bg-green-700'} style={{width:(Math.abs(Number(net))/peak*100)+'%'}}/></div>
                  <span>{Number(net).toFixed(2)}</span>
                </div>)}
              </div>}
              <div className="overflow-x-auto p-5">{renderTable()}</div>
            </section>
          </div>
        </div>
      </div>
      <div className="pdf-report" style={{ background: 'white', color: '#243126', padding: 20, maxWidth: 1100, margin: '0 auto' }}>
        <header style={{ borderBottom: '5px solid #1b6028', paddingBottom: 16, marginBottom: 20 }}>
          <h1 style={{ color: '#1b6028' }}>DAIRY MANAGEMENT SYSTEM</h1>
          <p>REPORT DATE: {new Date().toLocaleDateString()}</p>
        </header>
        <h2>{report.title}</h2><p>{result?.scope}</p>
        {renderTable(true)}
        <p>{summaryCards.map(c=>c.title+' '+c.value).join(' / ')}</p>
      </div>
    </main>
  )
}
