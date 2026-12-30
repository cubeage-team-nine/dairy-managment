export function formError(error, fallback) {
  const detail = error.response?.data?.detail
  if (typeof detail === 'string') return detail || fallback
  if (!Array.isArray(detail)) return fallback
  return detail.map((issue) => {
    const key = issue?.loc?.at?.(-1)
    if (key === 'mobile_number') return 'Enter a valid mobile number using digits and an optional leading +.'
    if (typeof issue?.msg !== 'string') return ''
    return typeof key === 'string' ? key.replaceAll('_', ' ') + ': ' + issue.msg : issue.msg
  }).filter(Boolean).join(' · ') || fallback
}

export const mobileInput = {
  minLength: 10,
  maxLength: 20,
  pattern: '[+]?[0-9]{10,20}',
  title: 'Enter digits and an optional leading +.',
}
