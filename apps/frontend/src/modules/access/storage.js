import api from '../../core/services/api'

const scopeKey = id => 'dairy.device.' + id
const prefix = id => 'dairy.queue.' + id + '.'
const key = entry => prefix(entry.user_id) + entry.operation_id
export const device = id => JSON.parse(localStorage.getItem(scopeKey(id)) || 'null')

export function resume(token) {
  try {
    const { sub, exp, role, jti } = JSON.parse(atob(token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')))
    if (role === 'FARMER' && exp * 1000 > Date.now() && jti && device(sub)?.session === jti) {
      return { id: sub, role, has_farm: true, offline: true }
    }
  } catch { /* A damaged or expired session requires online sign-in. */ }
  return null
}

export function trust(scope, token) {
  const { sub, jti } = JSON.parse(atob(token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')))
  if (sub !== scope.user_id || !jti) throw Error('Account mismatch.')
  localStorage.setItem(scopeKey(sub), JSON.stringify({...scope, session: jti}))
}

export function queue(id) {
  return Object.keys(localStorage).filter(k => k.startsWith(prefix(id)))
    .map(k => JSON.parse(localStorage.getItem(k)))
    .filter(row => row?.user_id === id).sort((a,b) => a.time - b.time)
}

export function save(row) {
  localStorage.setItem(key(row), JSON.stringify(row))
  window.dispatchEvent(new Event('queuechange'))
}

export function discard(row) {
  localStorage.removeItem(key(row))
  window.dispatchEvent(new Event('queuechange'))
}

const running = new Map()
export function sync(id, retry) {
  if (!navigator.onLine) return Promise.resolve()
  if (running.has(id)) return running.get(id)
  const work = send(id, retry).finally(() => running.delete(id))
  running.set(id, work)
  return work
}

async function send(id, retry) {
  const rows = queue(id).filter(row => retry ? row.operation_id === retry : !row.conflict)
  if (!rows.length) return
  const { data } = await api.get('/auth/me', { timeout: 10000 })
  if (data.id !== id || data.role !== 'FARMER') throw Error('Account mismatch.')
  for (const row of rows) {
    const { user_id, operation_id, kind, data } = row
    const current = JSON.parse(localStorage.getItem(key(row)) || 'null')
    if (!current || (current.conflict && !retry)) continue
    try {
      const result = await api.post('/farmer/sync', {user_id, operation_id, kind, data}, {timeout: 15000})
      if (result.data.synced === true) {
        localStorage.setItem('dairy.synced.' + id, new Date().toISOString())
        discard(row)
      }
    } catch (error) {
      if (![400, 404, 409, 422].includes(error.response?.status)) throw error
      const detail = error.response.data.detail
      if (localStorage.getItem(key(row))) save({...row, conflict: typeof detail === 'string' ? detail : 'Check your entry'})
    }
  }
}
