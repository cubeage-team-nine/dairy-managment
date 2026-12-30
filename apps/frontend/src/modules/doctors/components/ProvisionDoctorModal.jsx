import { useState } from 'react'
import CommonModal from '../../../components/modals/CommonModal'
import { formError, mobileInput } from '../../auth/formErrors'
import { createAdminDoctor } from '../doctors.service'

const fields = [
  ['full_name', 'Full name', 'text', { required: true, maxLength: 150 }],
  ['email', 'Email', 'email', { required: true }],
  ['mobile_number', 'Mobile number', 'tel', { required: true, ...mobileInput }],
  ['qualification', 'Qualification', 'text', { maxLength: 255 }],
  ['specialization', 'Specialization', 'text', { maxLength: 255 }],
  ['registration_number', 'Registration number', 'text', { maxLength: 100 }],
  ['experience_years', 'Experience (years)', 'number', { min: 0, max: 2147483647 }],
  ...[['password', 'Password'], ['confirm_password', 'Confirm password']].map(([key, label]) =>
    [key, label, 'password', { required: true, minLength: 8, maxLength: 72, autoComplete: 'new-password' }]),
]

export default function ProvisionDoctorModal({ onClose, onCreated }) {
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  async function submit(event) {
    event.preventDefault()
    if (saving) return
    const payload = { role: 'DOCTOR' }
    for (const [key, value] of new FormData(event.currentTarget)) {
      if (value.trim()) payload[key] = key.includes('password') ? value : value.trim()
    }
    setSaving(true)
    setError('')
    try {
      await createAdminDoctor(payload)
      onCreated()
    } catch (err) {
      setError(formError(err, 'Could not create this Doctor account.'))
      setSaving(false)
    }
  }

  return (
    <CommonModal isOpen title="Add Doctor" onClose={() => !saving && onClose()}>
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={submit}>
        <p className="text-sm text-gray-600 sm:col-span-2">Approve the new account in Pending Requests to enable login.</p>
        {fields.map(([name, label, type, options]) => (
          <label key={name} className="text-sm font-medium">{label}{options.required && ' *'}
            <input className="mt-1 w-full rounded-lg border px-3 py-2" name={name} type={type} {...options} />
          </label>
        ))}
        {error && <p role="alert" className="text-sm text-red-700 sm:col-span-2">{error}</p>}
        <button disabled={saving} className="rounded-lg bg-green-700 p-3 text-white sm:col-span-2">
          {saving ? 'Saving…' : 'Create pending account'}
        </button>
      </form>
    </CommonModal>
  )
}
