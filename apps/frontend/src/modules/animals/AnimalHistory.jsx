import { useEffect, useState } from 'react'
import { getAnimalHistory } from './animals.service'

function age(dob) {
  if (!dob) return 'Unknown'
  const birth = new Date(dob + 'T00:00:00')
  const now = new Date()
  let months = (now.getFullYear() - birth.getFullYear()) * 12 + now.getMonth() - birth.getMonth()
  if (now.getDate() < birth.getDate()) months--
  return months < 0 ? 'Check birth date' : Math.floor(months / 12) + ' yr ' + months % 12 + ' mo'
}

export default function AnimalHistory({ animal, pans }) {
  const [history, setHistory] = useState(null)
  const panName = id => pans.find(pan => pan.id === id)?.name || id || 'Registration'
  useEffect(() => {
    let active = true
    getAnimalHistory(animal.id)
      .then(({ data }) => { if (active) setHistory(data) })
      .catch(() => { if (active) setHistory({ error: true }) })
    return () => { active = false }
  }, [animal.id])

  return (
    <section className="col-span-full space-y-2 rounded-lg bg-green-50 p-4 text-sm">
      <p className="break-all">Animal ID {animal.id}</p>
      <p>Age {age(animal.date_of_birth)}</p>
      <h3 className="font-semibold">Linked records and history</h3>
      {!history ? 'Loading history...' : history.error ? 'Unable to load history.' : (
        <>
          <div className="flex flex-wrap gap-3 capitalize">
            {Object.entries(history.counts).map(([key, count]) => <span key={key}>{key} ({count})</span>)}
          </div>
          <details><summary className="cursor-pointer font-medium">Health and daily milk history</summary>
            {history.timeline?.map(row => <p className="border-t py-1" key={row.id || row.day}>
              {row.day} ? {row.kind} {row.kind === 'Milk' ? (row.litres == null ? 'Unrecorded' : row.litres + ' L') : row.id.slice(0,8)}
              {row.status && ' ? ' + row.status}
              {row.previous_id && ' ? Previous ' + row.previous_id.slice(0,8)}
              {row.request_id && ' ? Request ' + row.request_id.slice(0,8)}
            </p>)}
          </details>
          {!history.events.length && <p>No moves or status changes recorded.</p>}
          {history.events.map((event, index) => (
            <p key={index} className="break-words border-t pt-2">
              {new Date(event.at).toLocaleString()} {' '}
              {event.status ? [event.previous, event.status].filter(Boolean).join(' to ')
                : panName(event.source) + ' to ' + panName(event.destination)}
              {event.reason && ' - ' + event.reason}
            </p>
          ))}
        </>
      )}
    </section>
  )
}
