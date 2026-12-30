import { t, language } from '../access/language'

const categories = {
  COW: ['FEMALE_CALF', 'HEIFER', 'MILKING_COW', 'DRY_COW'],
  BUFFALO: ['FEMALE_CALF', 'PADI', 'MILKING_BUFFALO', 'DRY_BUFFALO'],
}

export default function CategoryField({ form, setForm, disabled, input }) {
  const options = categories[form.animal_type.toUpperCase()]
  if (!options) return null
  return (
    <label className="text-sm font-medium">{t("Category")}
      <select required disabled={disabled} className={input} value={form.category}
        onChange={event => setForm({ ...form, category: event.target.value })}>
        <option value="">{language() === "en" ? "Select category" : t("Choose")}</option>
        {(form.gender === 'MALE' ? ['MALE_CALF'] : options).map(value => (
          <option key={value} value={value}>{language() === 'en' ? value.replaceAll('_', ' ') : t(value)}</option>
        ))}
      </select>
    </label>
  )
}
