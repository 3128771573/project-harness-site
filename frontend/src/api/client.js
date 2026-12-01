import axios from 'axios'
import { endSession, isSessionError, sessionNotice } from '../stores/sessionNotice'

const api = axios.create({ baseURL: '/api/v1', timeout: 60000 })
function read(key) { try { return localStorage.getItem(key) } catch { return null } }
let epoch = 0, observedAccess = read('harness_access'), observedRefresh = read('harness_refresh')
function sessionKey(token) {
  try {
    const payload = JSON.parse(atob(token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')))
    return payload.sub && payload.sid ? `${payload.sub}:${payload.sid}` : null
  } catch { return null }
}
function syncEpoch() {
  const access = read('harness_access'), refresh = read('harness_refresh')
  if (access !== observedAccess || refresh !== observedRefresh) {
    const previous = sessionKey(observedAccess), current = sessionKey(access)
    // Rotation in another tab keeps the same server session; a new login does not.
    if (!previous || previous !== current) epoch++
    observedAccess = access; observedRefresh = refresh
  }
  return epoch
}
function changed(config) { return config && config._sessionEpoch !== syncEpoch() }
function cancelled() { return new axios.CanceledError('登录状态已变化，已忽略旧请求') }
api.interceptors.request.use((config) => {
  const token = read('harness_access')
  config._sessionEpoch = syncEpoch()
  config._sessionAccess = token
  if (!token && sessionNotice.value?.kind === 'ended' && !config.url?.startsWith('/auth/')) {
    throw new axios.CanceledError('会话已结束，等待用户选择')
  }
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})
let refreshing = null
api.interceptors.response.use((response) => {
  if (changed(response.config)) throw cancelled()
  return response
}, async (error) => {
  const original = error.config
  if (changed(original)) return Promise.reject(cancelled())
  if (error.response?.data?.detail?.code === 'site_maintenance') {
    window.dispatchEvent(new CustomEvent('harness:maintenance', {detail:error.response.data.detail.availability}))
    return Promise.reject(error)
  }
  const sessionError = isSessionError(error)
  if (sessionError) { endSession(sessionError); return Promise.reject(error) }
  if (sessionNotice.value?.kind === 'ended') return Promise.reject(error)
  if (error.response?.status !== 401 || !original || original._retried || original.url?.startsWith('/auth/')) {
    return Promise.reject(error)
  }
  original._retried = true
  if (original._sessionAccess !== read('harness_access')) return api(original)
  const refresh = read('harness_refresh')
  if (refresh) {
    try {
      if (!refreshing || refreshing.token !== refresh) {
        const task = { token: refresh, promise: null }
        task.promise = axios.post('/api/v1/auth/refresh', { refresh_token: refresh }, { timeout: 15000 })
          .then(({ data }) => {
            // A late response must not restore a logged-out account or overwrite a newer login.
            if (read('harness_refresh') !== refresh || changed(original)) throw cancelled()
            localStorage.setItem('harness_access', data.access_token)
            localStorage.setItem('harness_refresh', data.refresh_token)
            localStorage.setItem('harness_user', JSON.stringify(data.user))
            observedAccess = data.access_token; observedRefresh = data.refresh_token
            window.dispatchEvent(new Event('harness-auth-change'))
            return data
          }).finally(() => { if (refreshing === task) refreshing = null })
        refreshing = task
      }
      const data = await refreshing.promise
      if (read('harness_access') !== data.access_token || read('harness_refresh') !== data.refresh_token) throw cancelled()
      original.headers.Authorization = `Bearer ${data.access_token}`
      return api(original)
    } catch (refreshError) {
      if (changed(original)) return Promise.reject(cancelled())
      const detail = isSessionError(refreshError)
      if (detail) { endSession(detail); return Promise.reject(error) }
      // Another tab may have consumed the same rotating credential first.
      if (read('harness_refresh') !== refresh && read('harness_access')) return api(original)
      if (axios.isCancel(refreshError)) return Promise.reject(cancelled())
      // Offline/timeouts do not prove that the login has ended. Keep credentials for retry.
      if (!refreshError.response || refreshError.response.status >= 500) return Promise.reject(refreshError)
    }
  }
  for (const key of ['harness_access', 'harness_refresh', 'harness_user']) try { localStorage.removeItem(key) } catch { /* Storage may be unavailable. */ }
  window.dispatchEvent(new Event('harness-auth-ended'))
  if (window.location.pathname !== '/login') window.location.href = '/login'
  return Promise.reject(error)
})
export default api
