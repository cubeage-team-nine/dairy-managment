import { useState, useEffect } from 'react'
import { useAuth } from '../../core/hooks/useAuth'
import { queue, device, discard, save, sync } from './storage'
import { t } from './language'

const field = 'block mt-1 w-full rounded-lg border p-2 bg-white'
const button = 'rounded-lg bg-green-800 px-4 py-2 text-white disabled:opacity-50'

export default function OfflineEntries() {
  const { user } = useAuth()
  const id = user.id
  const scope = device(id)
  const synced = localStorage.getItem('dairy.synced.' + id)
  const [rows, setRows] = useState(() => queue(id))
  const [kind, setKind] = useState('milk')
  const [species, setSpecies] = useState('COW')
  const [message, setMessage] = useState('')
  useEffect(() => {
    const refresh = () => setRows(queue(id))
    window.addEventListener('queuechange', refresh)
    window.addEventListener('storage', refresh)
    return () => {
      window.removeEventListener('queuechange', refresh)
      window.removeEventListener('storage', refresh)
    }
  }, [id])
  function retry(operation) {
    setMessage('')
    sync(id, operation).catch(() => setMessage('Sync paused. Check connection and sign in again.'))
  }
  function submit(event) {
    event.preventDefault()
    const form = event.currentTarget
    const data = Object.fromEntries([...new FormData(form)].filter(([,v]) => v.trim()))
    if (kind === 'milk') {
      if (!data.morning_quantity && !data.evening_quantity) return setMessage('Enter at least one quantity')
      data.farm_id = scope.pans.find(p => p.id === scope.animals.find(a => a.id === data.animal_id).pan_id).farm_id
    } else if (kind === 'animal') {
      if (!data.tag_number) return setMessage('Enter tag number')
      data.gender = data.category === 'MALE_CALF' ? 'MALE' : 'FEMALE'
    } else if (!data.symptoms) return setMessage('Enter observations')
    try {
      save({ user_id: id, operation_id: crypto.randomUUID(), kind, data, time: event.timeStamp + performance.timeOrigin })
    } catch {
      setMessage('Device storage failed')
      return
    }
    form.reset()
    setSpecies('COW')
    setMessage('Saved on device')
  }
  const animals = scope?.animals.filter(a => kind !== 'milk' || a.milking)
  return <section className="space-y-4 rounded-xl border bg-white p-5 text-sm">
    <h2 className="text-lg font-semibold">{t('Offline entries')}</h2>
    {!scope ? <p>{t('Set up online in Settings')}</p> : !navigator.onLine &&
      <form key={kind} onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        <label>{t('Type')}<select  className={field} value={kind}
          onChange={e => {setKind(e.target.value); setMessage(''); setSpecies('COW')}}>
          {['milk','animal','health'].map(v => <option key={v} value={v}>{t(v)}</option>)}
        </select></label>
        {kind === 'animal' ? <>
          <label>{t("Pen")}<select className={field} name="pan_id" required>
            {scope.pans.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select></label>
          <label>{t('Tag number')}<input required className={field} name="tag_number" maxLength={100}/></label>
          <label>{t('Species')}<select className={field} name="animal_type" value={species} onChange={e => setSpecies(e.target.value)}>
            {['COW','BUFFALO'].map(v => <option key={v} value={v}>{t(v)}</option>)}
          </select></label>
          <label>{t('Category')}<select key={species} className={field} name="category" required defaultValue="">
            <option value="" disabled>{t('Choose')}</option>
            {['FEMALE_CALF','MALE_CALF',species === 'COW' ? 'HEIFER' : 'PADI','MILKING_'+species,'DRY_'+species]
              .map(v => <option key={v} value={v}>{t(v)}</option>)}
          </select></label>
        </> : <>
          <label>{t('animal')}<select required className={field} name="animal_id" defaultValue="">
            <option value="" disabled>{t('Choose')}</option>
            {animals.map(a => <option key={a.id} value={a.id}>{a.tag}</option>)}
          </select></label>
          <label>{t('Date')}<input required type="date" name={kind === 'milk' ? 'record_date' : 'visit_date'} className={field}/></label>
          {kind === 'milk' ? ['morning_quantity','evening_quantity','milk_rate','fat','snf'].map(v =>
            <label key={v}>{t(v)}<input className={field} type="number" min="0" step="0.01" name={v}/></label>)
            : <label>{t('Observations')}<textarea required className={field} name="symptoms"/></label>}
        </>}
        <button className={button}>{t('Save on device')}</button>
      </form>}
    <p role="status">{t(message)}</p>
    {synced && <p className="text-green-800">{t('Synced')} {new Date(synced).toLocaleString()}</p>}
    <p>{t('Pending')} · {rows.length}</p>
    {rows.map(row => <article key={row.operation_id} className="border-t py-3">
      <strong>{t(row.kind)} · {new Date(row.time).toLocaleString()}</strong>
      <p className="break-words">{scope?.animals.find(a => a.id === row.data.animal_id)?.tag ||
        scope?.pans.find(p => p.id === row.data.pan_id)?.name} {Object.entries(row.data)
        .filter(([k]) => !k.endsWith('_id')).map(([k,v]) => t(k)+' '+v).join(' · ')}</p>
      {row.conflict && <p role="alert" className="text-red-700">{t('Review required')} · {t(row.conflict)}</p>}
      {navigator.onLine && <button className="mr-4 underline" onClick={() => retry(row.operation_id)}>{t('Retry')}</button>}
      {row.conflict && <button className="underline" onClick={() => {
        if (confirm(t('Discard this entry?'))) discard(row)
      }}>{t('Discard')}</button>}
    </article>)}
  </section>
}
