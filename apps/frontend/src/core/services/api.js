import axios from 'axios'
import { STORAGE_KEYS } from '../constants/app.constants.js'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || '/api/v1',
})

const stored = () => localStorage.getItem(STORAGE_KEYS.AUTH_TOKEN)
  || sessionStorage.getItem(STORAGE_KEYS.AUTH_TOKEN)
let token = stored()
export const sessionToken = () => token
export function bindSession() { token = stored() }

window.addEventListener('storage', e => {
  if ((!e.key || e.key === STORAGE_KEYS.AUTH_TOKEN) && stored() !== token) location.reload()
})
api.interceptors.request.use((config) => {
  if (stored() !== token) throw Error('Account changed')
  if (token) config.headers.Authorization = 'Bearer ' + token
  return config
}, error => { throw error }, { synchronous: true })

export default api
