import api from '../../core/services/api.js'
import { withMutationToast } from '../../core/services/toastNotifications.js'

export const transferAnimal = (id, payload) => api.post('/animals/' + id + '/transfer', payload)

export const getAnimalHistory = (id) => api.get('/animals/' + id + '/history')

export const getAnimals = () => api.get('/animals')

export const createAnimal = (payload) => withMutationToast(api.post('/animals', payload), { success: 'Animal added successfully!', error: 'Failed to add animal.' })

export const updateAnimal = (id, payload) => api.put(`/animals/${id}`, payload)

export const deleteAnimal = (id) => withMutationToast(api.delete(`/animals/${id}`), { success: 'Animal removed successfully!', error: 'Failed to remove animal.' })
