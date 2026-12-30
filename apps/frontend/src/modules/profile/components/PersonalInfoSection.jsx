import { Link } from 'react-router-dom'
import RoutePath from '../../../core/constants/routes.constant.js'
import { mobileInput } from '../../auth/formErrors.js'
import { User, Mail, Phone, Shield, MapPin } from 'lucide-react'
import { ROLE_LABELS, USER_ROLES } from '../../../core/constants/app.constants.js'
import FormInput from '../../../components/forms/FormInput.jsx'
import ErrorMessage from '../../../components/common/ErrorMessage.jsx'
import { useProfileForm } from '../profile.hooks.js'

function InfoRow({ icon: Icon, label, value }) {
  return (
    <div className="flex items-center gap-3 border-b border-border py-4 last:border-b-0">
      <span className="flex size-9 shrink-0 items-center justify-center rounded-full bg-primary-soft text-primary">
        <Icon className="size-4" />
      </span>
      <div className="min-w-0">
        <p className="text-xs text-muted-foreground">{label}</p>
        <p className="truncate text-sm font-medium text-foreground">{value || '—'}</p>
      </div>
    </div>
  )
}

const farmerFields = [
  ['first_name', 'First Name', 100],
  ['middle_name', 'Middle Name', 100],
  ['last_name', 'Last Name', 100],
  ['village', 'Village', 150],
  ['pincode', 'PIN Code', 10],
]

function PersonalInfoSection() {
  const { user, isEditing, setIsEditing, isSaving, error, save } = useProfileForm()

  const farmer = user?.role === USER_ROLES.FARMER
  const handleSubmit = (event) => {
    event.preventDefault()
    const formData = new FormData(event.target)
    const values = Object.fromEntries(formData)
    if (farmer) {
      for (const [key] of farmerFields) values[key] = values[key].trim() || null
    }
    save(values)
  }

  if (!user) return null

  return (
    <div className="card p-6">
      <div className="mb-4 flex items-center justify-between">
        <h2 className="text-lg font-semibold text-foreground">Personal Info</h2>
        {!isEditing && (
          <button type="button" onClick={() => setIsEditing(true)} className="btn-outline">
            Edit Profile
          </button>
        )}
      </div>

      {isEditing ? (
        <form onSubmit={handleSubmit} className="space-y-4">
          {error && <ErrorMessage message={error} />}

          {farmer ? farmerFields.map(([key, label, maxLength]) => (
            <FormInput key={key} id={key} name={key} label={label}
              defaultValue={user[key] ?? ''} maxLength={maxLength}
              required={key === 'first_name'} pattern={key === 'first_name' ? '.*\\S.*' : undefined} />
          )) : (
            <FormInput id="full_name" name="full_name" label="Full Name" icon={User}
              defaultValue={user.full_name ?? ''} maxLength={150} required />
          )}
          <FormInput
            id="email"
            name="email"
            type="email"
            label="Email"
            icon={Mail}
            defaultValue={user.email ?? ''}
            required
          />
          <FormInput
            id="mobile_number"
            name="mobile_number"
            type="tel"
            {...mobileInput}
            label="Phone Number"
            icon={Phone}
            defaultValue={user.mobile_number ?? ''}
            required
          />

          <div className="flex items-center gap-3 pt-2">
            <button type="submit" disabled={isSaving} className="btn-primary disabled:opacity-60">
              {isSaving ? 'Saving...' : 'Save Changes'}
            </button>
            <button
              type="button"
              onClick={() => setIsEditing(false)}
              disabled={isSaving}
              className="btn-outline"
            >
              Cancel
            </button>
          </div>
        </form>
      ) : (
        <div>
          <InfoRow icon={User} label="Full Name" value={user.full_name} />
          {farmer && <>
            <InfoRow icon={MapPin} label="Village" value={user.village} />
            <InfoRow icon={MapPin} label="PIN Code" value={user.pincode} />
          </>}
          <InfoRow icon={Mail} label="Email" value={user.email} />
          <InfoRow icon={Phone} label="Phone Number" value={user.mobile_number} />
          <InfoRow icon={Shield} label="Role" value={ROLE_LABELS[user.role]} />
          {farmer && user.has_farm === false && (
            <Link to={RoutePath.FARMER_FARM} className="btn-primary mt-4">Continue to My Farm</Link>
          )}
        </div>
      )}
    </div>
  )
}

export default PersonalInfoSection
