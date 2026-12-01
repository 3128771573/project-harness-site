import { reactive } from 'vue'

const state = reactive({ items: [] })
let seq = 0

/** 弹出提示：type = info | success | error | warning */
export function toast(message, type = 'info', timeout = 2800) {
  if (!message) return
  const id = ++seq
  state.items.push({ id, message: String(message), type })
  if (timeout > 0) setTimeout(() => dismiss(id), timeout)
  return id
}

export function dismiss(id) {
  const index = state.items.findIndex((t) => t.id === id)
  if (index >= 0) state.items.splice(index, 1)
}

export function useToast() {
  return { toasts: state.items, toast, dismiss }
}

/** 从后端错误对象里取可读文案 */
export function errorText(e, fallback = '操作失败') {
  const detail = e?.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (detail && typeof detail === 'object' && typeof detail.message === 'string') return detail.message
  if (Array.isArray(detail)) return detail.map(item => item.msg || '').filter(Boolean).join('；') || fallback
  return e?.code === 'ERR_NETWORK' ? '网络连接失败，请检查网络后重试' : fallback
}
