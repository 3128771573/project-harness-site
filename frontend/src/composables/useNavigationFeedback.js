import { readonly, ref } from 'vue'

const loading = ref(false)
const failedPath = ref('')
let pendingPath = '', delay

// Cached navigation needs no animation; a slow chunk still gets feedback.
export function startNavigation(to) {
  clearTimeout(delay)
  pendingPath = to.fullPath
  failedPath.value = ''
  delay = setTimeout(() => { loading.value = true }, 150)
}

export function finishNavigation(to, duplicated = false) {
  if (!duplicated && pendingPath && to.fullPath !== pendingPath) return
  clearTimeout(delay)
  loading.value = false
  pendingPath = ''
}

export function failNavigation(_error, to) {
  if (!pendingPath || to?.fullPath !== pendingPath) return
  clearTimeout(delay)
  loading.value = false
  failedPath.value = to?.fullPath || pendingPath
  pendingPath = ''
}

export function useNavigationFeedback() {
  return {
    loading: readonly(loading), failedPath: readonly(failedPath),
    dismiss: () => { failedPath.value = '' },
    retry: () => {
      const target = failedPath.value
      if (!target) return
      const url = new URL(target, window.location.origin)
      if (url.origin === window.location.origin) window.location.assign(url.href)
    },
  }
}
