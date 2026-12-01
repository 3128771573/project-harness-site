import { ref } from 'vue'

const key = 'harness-page-analytics'
function read() {
  try { return localStorage.getItem(key) === 'allowed' } catch { return false }
}
// Optional page analysis is off until this browser explicitly opts in.
export const pageAnalyticsAllowed = ref(read())
export const privacyStorageError = ref(false)
export function setPageAnalyticsAllowed(value) {
  try {
    localStorage.setItem(key, value ? 'allowed' : 'denied')
    pageAnalyticsAllowed.value = !!value
    privacyStorageError.value = false
    return true
  } catch {
    pageAnalyticsAllowed.value = false
    privacyStorageError.value = true
    return false
  }
}
if (typeof window !== 'undefined') window.addEventListener('storage', event => {
  if (event.key === key || event.key === null) pageAnalyticsAllowed.value = read()
})
