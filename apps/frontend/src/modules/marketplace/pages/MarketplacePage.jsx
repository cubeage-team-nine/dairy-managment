import { useCallback, useEffect, useState } from 'react'
import { Store } from 'lucide-react'
import CommonModal from '../../../components/modals/CommonModal'
import api from '../../../core/services/api'
import { useAuth } from '../../../core/hooks/useAuth'
import { formError } from '../../auth/formErrors'

const field = 'mt-1 block w-full rounded-lg border bg-white p-2.5 text-sm'
const button = 'rounded-lg bg-green-800 px-4 py-2 text-sm text-white disabled:opacity-50'
const secondary = 'rounded-lg border bg-white px-3 py-2 text-sm text-green-800'
const categories = ['Equipment','Veterinary medicines','Mineral mixture','Cattle feed']
const money = n => Number(n).toLocaleString('en-IN',{ style:'currency', currency:'INR' })

export default function MarketplacePage() {
  const { user } = useAuth()
  const admin = user.role === 'ADMIN'
  const [tab, setTab] = useState('Animals')
  const [data, setData] = useState({listings:[],products:[],enquiries:[]})
  const [animals, setAnimals] = useState([])
  const [search, setSearch] = useState('')
  const [dialog, setDialog] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [loading, setLoading] = useState(true)
  const [notice, setNotice] = useState('')
  const load = useCallback(async () => {
    setLoading(true)
    try {
      const [catalogue, stock] = await Promise.all([api.get('/marketplace'), admin ? null : api.get('/animals')])
      setData(catalogue.data)
      setAnimals(stock?.data.items || [])
    } catch (e) { setError(formError(e,'Unable to refresh the marketplace.')) }
    finally { setLoading(false) }
  },[admin])
  useEffect(() => { load() }, [load])
  const open = (title, path, method='post', row={}) => {
    setError(''); setNotice(''); setDialog({title, path, method, row})
  }
  const submit = async event => {
    event.preventDefault()
    const payload = Object.fromEntries(new FormData(event.currentTarget))
    for (const key of ['capacity','lactation']) if (payload[key] === '') payload[key] = null
    if (payload.active) payload.active = payload.active === 'true'
    setBusy(true); setError('')
    try {
      await api.request({ url:'/marketplace/' + dialog.path, method:dialog.method, data:payload })
      setNotice(dialog.title === 'List animal' ? 'Submitted for Admin review.' : dialog.title === 'Confirm sale' ? 'Sale recorded. The animal is now Sold.' : 'Saved successfully.')
      if (dialog.title === 'List animal') setTab('My listings')
      setDialog(null); setSearch(''); await load()
    } catch (e) { setError(formError(e,'Unable to save. Refresh and try again.')) }
    finally { setBusy(false) }
  }
  const products = tab === 'Products'
  const rows = (products ? data.products : data.listings.filter(r => admin || (tab === 'My listings' ? r.mine : !r.mine)))
    .filter(r => [r.name,r.tag,r.category,r.species,r.breed,r.village,r.status,r.description].join(' ').toLowerCase().includes(search.toLowerCase()))
  const eligible = animals.filter(a => a.status === 'ACTIVE' && ['COW','BUFFALO'].includes(a.animal_type) &&
    !data.listings.some(r => r.animal_id === a.id && ['PENDING','APPROVED'].includes(r.status)))
  const alert = error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>
  return <main className="space-y-4 p-3 text-slate-800 md:p-4">
    <header className="flex flex-wrap items-center justify-between gap-4"><div>
      <h1 className="flex items-center gap-2 text-2xl font-bold"><Store/>Marketplace</h1>
      <p className="mt-1 text-sm text-slate-500">{admin ? 'Review animal listings and manage products.' : 'Browse approved animals and send enquiries. Payments are handled outside the app.'}</p>
    </div><div className="flex gap-2"><button className={secondary} onClick={load}>Refresh</button>
      <button className={button} onClick={() => admin ? open('Add product','products') : open('List animal','listings')}>{admin?'Add product':'List animal'}</button>
    </div></header>
    {!dialog && alert}{notice && <p role="status" className="rounded-lg bg-green-50 p-3 text-green-900">{notice}</p>}
    <section className="flex flex-wrap gap-2">{(admin ? ['Animals','Products','Enquiries'] : ['Animals','My listings','Products','Enquiries']).map(t =>
      <button key={t} className={tab === t ? button : secondary} onClick={() => {setTab(t);setSearch('')}}>{t}</button>)}
      {tab !== 'Enquiries' && <input className="ml-auto rounded-lg border p-2 text-sm" placeholder="Search marketplace" value={search} onChange={e => setSearch(e.target.value)}/>}
    </section>
    {loading ? <p>Loading marketplace...</p> : tab === 'Enquiries' ? <div className="space-y-3">
      {!data.enquiries.length && <p>No enquiries yet.</p>}
      {data.enquiries.map(m => {
        const target = [...data.products,...data.listings].find(t=>t.id===m.target)
        return <article key={m.id} className="rounded-xl border bg-white p-4"><strong>{m.sent?'Sent':'Received'} / {target?.name || target?.tag || target?.species || m.target.slice(0,8)}</strong>
          <p className="text-xs text-slate-500">{new Date(m.created_at).toLocaleString()}</p><p className="mt-2 break-words">{m.message}</p></article>
      })}
    </div> : <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
      {!rows.length && <p>No matching listings.</p>}
      {rows.map(r => <article key={r.id} className="space-y-3 rounded-xl border bg-white p-5 shadow-sm">
        <p className="text-xs font-semibold uppercase text-green-800">{products ? r.category : r.status} {products && !r.active && ' / Hidden'}</p>
        <h2 className="text-lg font-semibold">{products ? r.name : [r.tag,r.species,r.breed].filter(Boolean).join(' / ')}</h2>
        {products ? <p className="break-words text-sm">{r.description}</p> : <>
          <p>{r.village || 'Village unspecified'} / {money(r.asking_price)} asking</p>
          <p className="text-sm">Milk capacity {r.capacity ?? 'Unknown'} L/day / Lactation {r.lactation ?? 'Unknown'}</p>
          {r.sale_amount && <p>Sold {r.sale_date} / {money(r.sale_amount)}</p>}
          {r.available === false && r.status !== 'SOLD' && <p>Animal retired</p>}
        </>}
        <div className="flex flex-wrap gap-2">
          {admin && products && <button className={secondary} onClick={()=>open('Edit product','products/'+r.id,'put',r)}>Edit product</button>}
          {admin && r.available && r.status === 'PENDING' && ['APPROVED','REJECTED'].map(d=>
            <button key={d} className={secondary} onClick={()=>open(d==='APPROVED'?'Approve listing':'Reject listing','listings/'+r.id+'/review?decision='+d,'patch',r)}>{d==='APPROVED'?'Approve':'Reject'}</button>)}
          {!admin && !r.mine && <button className={button} onClick={()=>open('Send enquiry',(products?'products/':'listings/')+r.id+'/enquiries')}>Enquire</button>}
          {r.mine && r.available && r.status === 'APPROVED' && <button className={button} onClick={()=>open('Confirm sale','listings/'+r.id+'/sale','post',r)}>Record sale</button>}
          {r.mine && ['APPROVED','PENDING'].includes(r.status) && <button className={secondary} onClick={()=>open('Withdraw listing','listings/'+r.id+'/withdraw','patch',r)}>Withdraw</button>}
        </div>
      </article>)}
    </section>}
    <CommonModal isOpen={!!dialog} onClose={()=>!busy && setDialog(null)} title={dialog?.title}>
      {dialog && <form key={dialog.path} onSubmit={submit} className="space-y-4 text-sm">{alert}
        {dialog.row.tag && <p>Animal {dialog.row.tag}</p>}
        {dialog.title === 'List animal' && <>
          <label className="block">Animal<select name="animal_id" required className={field}><option value="">Choose active animal</option>{eligible.map(a=><option key={a.id} value={a.id}>{a.tag_number} / {a.animal_type}</option>)}</select></label>
          <label className="block">Asking price (INR)<input className={field} required type="number" min="0.01" step="0.01" name="asking_price"/></label>
          <label className="block">Milk capacity (L/day, optional)<input className={field} type="number" min="0" step="0.01" name="capacity"/></label>
          <label className="block">Lactation (optional)<input className={field} type="number" min="0" name="lactation"/></label>
          <p>Listing leaves stock and income unchanged. Only the village is shared for location.</p>
        </>}
        {dialog.title === 'Confirm sale' && <>
          <label className="block">Actual sale date<input name="sale_date" required type="date" className={field}/></label>
          <label className="block">Final price (INR)<input name="sale_amount" required type="number" min="0.01" step="0.01" className={field}/></label>
          <p className="text-amber-800">This retires the animal and posts income once. The sale cannot be reversed.</p>
        </>}
        {dialog.title.endsWith('product') && <>
          <label className="block">Product name<input name="name" required maxLength={150} defaultValue={dialog.row.name} className={field}/></label>
          <label className="block">Category<select name="category" className={field} defaultValue={dialog.row.category}>{categories.map(c=><option key={c}>{c}</option>)}</select></label>
          <label className="block">Description<textarea name="description" maxLength={2000} defaultValue={dialog.row.description} className={field}/></label>
          <label className="block">Visibility<select name="active" className={field} defaultValue={String(dialog.row.active ?? true)}><option value="true">Listed</option><option value="false">Hidden</option></select></label>
        </>}
        {dialog.title === 'Send enquiry' && <label className="block">Message to the seller or catalogue manager<textarea required maxLength={1000} name="message" className={field}/></label>}
        <div className="flex justify-end gap-2"><button type="button" className={secondary} disabled={busy} onClick={()=>setDialog(null)}>Cancel</button>
          <button className={button} disabled={busy}>{busy?'Saving...':dialog.title}</button></div>
      </form>}
    </CommonModal>
  </main>
}
