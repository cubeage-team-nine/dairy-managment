const input = 'mt-1 w-full rounded-lg border bg-white p-2.5 text-sm'
const short = id => id?.slice(0, 8)

export function RecordHistory({ record }) {
  const fields = entry => Object.entries(entry).filter(([key, value]) =>
    !['revisions', 'can_edit', 'animal_id', 'doctor_id', 'id', 'updated_at', 'created_at'].includes(key)
    && value != null && value !== '')
  return <div className="col-span-full space-y-2 text-sm">
    <strong>{record.doctor_id ? 'Doctor' : 'Farmer'} ? {short(record.id)}</strong>
    {[record, ...(record.revisions || []).slice().reverse()].map((entry, index) =>
      <details key={index} open={!index} className="rounded-lg border p-3">
        <summary className="cursor-pointer font-medium text-green-800">{index ? 'Saved history ? ' + new Date(entry.changed_at).toLocaleString() : 'Current entry'}</summary>
        <dl className="mt-2 grid grid-cols-2 gap-2">{fields(entry).map(([key, value]) =>
          <div key={key}><dt className="text-xs capitalize text-slate-500">{key.replaceAll('_', ' ')}</dt>
            <dd className="break-words">{typeof value === 'boolean' ? (value ? 'Yes' : 'No') : String(value)}</dd></div>)}</dl>
      </details>)}
  </div>
}

export function RecordFields({ form, setForm, records, editing, mastitis, doctor, animals }) {
  const set = patch => setForm(current => ({ ...current, ...patch }))
  const field = (key, label, type = 'date') => <label key={key} className="text-sm">{label}
    <input type={type} name={key} value={form[key] || ''} onChange={e => set({ [key]: e.target.value })} className={input}/>
  </label>
  const requests = animals?.find(a => a.id === form.animal_id)?.accepted_requests || []
  const options = records.filter(r => r.animal_id === form.animal_id && (!form.recurrence || r.status === 'RECOVERED'))
  const symptoms = (form.symptoms || '').split(', ').filter(Boolean)
  return <>
    {!editing && doctor && requests.length > 1 && <label className="text-sm">Accepted request
      <select required className={input} value={form.request_id || ''} onChange={e => set({ request_id: e.target.value })}>
        <option value="">Choose request</option>{requests.map(id => <option key={id}>{id}</option>)}
      </select></label>}
    {!editing && mastitis && <label className="self-center text-sm"><input type="checkbox" checked={!!form.recurrence}
      onChange={e => set({ recurrence: e.target.checked, previous_id: '' })}/> Recurrence after recovery</label>}
    {!editing && <label className="text-sm">Previous entry
      <select name="previous_id" className={input} required={!!form.recurrence} value={form.previous_id || ''} onChange={e => set({ previous_id: e.target.value })}>
        <option value="">{form.recurrence ? 'Choose recovered episode' : 'Independent entry'}</option>
        {options.map(r => <option key={r.id} value={r.id}>{r.observed_date || r.test_date || r.visit_date} ? {r.status || r.disease || 'Visit'} ? {short(r.id)}</option>)}
      </select></label>}
    {mastitis && <>
      {field('observed_date', 'Observation date')}
      <label className="text-sm">Affected quarter<select name="affected_quarter" className={input} value={form.affected_quarter || ''} onChange={e => set({ affected_quarter: e.target.value })}>
        <option value="">Unspecified</option>{[...new Set(['LF','RF','LR','RR',form.affected_quarter].filter(Boolean))].map(q => <option key={q}>{q}</option>)}
      </select></label>
      <fieldset className="col-span-full flex flex-wrap gap-3 text-sm"><legend className="mb-1">Observed symptoms</legend>
        {['Swelling','Redness','Clots','Reduced milk'].map(s => <label key={s}>
          <input type="checkbox" checked={symptoms.includes(s)} onChange={e => set({ symptoms: (e.target.checked ? [...symptoms, s] : symptoms.filter(v => v !== s)).join(', ') })}/> {s}
        </label>)}
      </fieldset>
      {!doctor && field('symptoms', 'Symptoms and notes', 'text')}
      {field('test_date', 'Actual test date')}
      {field('test_name', 'Test name (e.g. CMT)', 'text')}
      {field('result', 'Recorded result', 'text')}
      {doctor && field('recovery_date', 'Recovery date')}
    </>}
    {(!mastitis || doctor) && <>{field('treatment_start_date','Treatment start')}{field('treatment_end_date','Treatment end')}</>}
    {!mastitis && <>{field('vaccination_date','Vaccination date')}
      <label className="self-center text-sm"><input type="checkbox" checked={!!form.vaccination_completed} onChange={e => set({ vaccination_completed: e.target.checked })}/> Vaccination completed</label></>}
  </>
}
