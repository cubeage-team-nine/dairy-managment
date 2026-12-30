import { sessionToken } from '../../core/services/api'
import labels from './labels.json'

function preference() {
  try {
    const token = sessionToken().split('.')[1].replace(/-/g, '+').replace(/_/g, '/')
    return 'dairy.language.' + JSON.parse(atob(token)).sub
  } catch { return 'dairy.language.guest' }
}

export function language() {
  return localStorage.getItem(preference()) || 'en'
}

export function chooseLanguage(code) {
  localStorage.setItem(preference(), code)
  location.reload()
}

export function t(key) {
  const index = ['en', 'hi', 'mr'].indexOf(language())
  return Object.hasOwn(labels, key) ? labels[key][index] ?? key : key
}
