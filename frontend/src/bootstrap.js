import {warmEntryRequests} from './utils/entryRequests'

// Start authoritative checks while the application and route code download.
warmEntryRequests()
if (location.pathname === '/') import('./views/LandingView.vue').catch(() => {})
import('./main').catch(() => {
  const root = document.getElementById('app')
  if (!root || root.childNodes.length) return
  const message = document.createElement('p'), retry = document.createElement('button')
  message.textContent = '页面暂时无法加载，请检查网络后重试。'
  retry.textContent = '重新加载'; retry.type = 'button'
  retry.addEventListener('click', () => location.reload())
  root.append(message, retry)
})
