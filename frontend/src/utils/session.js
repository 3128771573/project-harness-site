export async function logoutSession() {
  const refresh = localStorage.getItem('harness_refresh')
  localStorage.removeItem('harness_access')
  localStorage.removeItem('harness_refresh')
  localStorage.removeItem('harness_user')
  if (refresh) {
    try {
      await fetch('/api/v1/auth/logout', {
        method: 'POST', keepalive: true, signal: AbortSignal.timeout(5000), headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: refresh }),
      })
    } catch { /* 本地登录态已清除 */ }
  }
}
