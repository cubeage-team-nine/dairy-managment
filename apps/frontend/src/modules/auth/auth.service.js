import api from '../../core/services/api.js'

export const signup = (payload) => api.post('/auth/signup', payload)

export const login = (credentials) => api.post('/auth/login', credentials)

export const panelLogin = (credentials) => api.post('/auth/panel-login', credentials)

export const adminLogin = (credentials) => api.post('/auth/admin/login', credentials)

export const logout = () => api.post('/auth/logout', null, { timeout: 5000 })

export const getMe = () => api.get('/auth/me')

export const updateProfile = (payload) => api.patch('/auth/me', payload)

export const changePassword = (payload) => api.post('/auth/change-password', payload)
