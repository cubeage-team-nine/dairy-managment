import { formError } from '../auth/formErrors.js'
import { useCallback, useEffect, useState } from 'react'
import { useAuth } from '../../core/hooks/useAuth.js'
import { updateProfile, changePassword } from '../auth/auth.service.js'
import { getNotifications, updateReminder } from '../notifications/notifications.service.js'

export function useProfileForm() {
  const { user, updateUser } = useAuth()
  const [isEditing, setIsEditing] = useState(false)
  const [isSaving, setIsSaving] = useState(false)
  const [error, setError] = useState('')

  const save = async (payload) => {
    setIsSaving(true)
    setError('')
    try {
      const { data } = await updateProfile(payload)
      updateUser(data)
      setIsEditing(false)
    } catch (err) {
      setError(formError(err, 'Failed to update profile.'))
    } finally {
      setIsSaving(false)
    }
  }

  return { user, isEditing, setIsEditing, isSaving, error, save }
}

export function useChangePassword() {
  const [isSaving, setIsSaving] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState(false)

  const save = async (payload) => {
    setIsSaving(true)
    setError('')
    setSuccess(false)
    try {
      await changePassword(payload)
      setSuccess(true)
    } catch (err) {
      setError(formError(err, 'Failed to change password.'))
    } finally {
      setIsSaving(false)
    }
  }

  return { isSaving, error, success, save }
}

export function useNotifications() {
  const [notifications, setNotifications] = useState([])

  const loadNotifications = useCallback(async () => {
    try {
      const response = await getNotifications()
      const items = response?.items || []
      setNotifications(
        items.map((item) => ({
          id: item.id,
          source: item.source,
          message: item.description ? `${item.title} — ${item.description}` : item.title,
          timestamp: item.updated_at || item.reminder_date,
          isRead: Boolean(item.is_read),
        })),
      )
    } catch {
      setNotifications([])
    }
  }, [])

  useEffect(() => {
    loadNotifications()
  }, [loadNotifications])

  const markAsRead = async (id) => {
    const target = notifications.find((item) => item.id === id)
    if (!target || target.isRead || target.source !== 'FARMER_REMINDER') return
    try {
      await updateReminder(id, { is_read: true })
      setNotifications((current) =>
        current.map((item) => (item.id === id ? { ...item, isRead: true } : item)),
      )
    } catch {
      // Keep current unread state if the server update fails
    }
  }

  return { notifications, markAsRead }
}
