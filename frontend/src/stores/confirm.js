import { reactive } from 'vue'
export const confirmation = reactive({ open: false, title: '', message: '', label: '', danger: false })
let resolveCurrent
export function confirmAction({ title, message, label = '确认', danger = false }) {
  if (resolveCurrent) resolveCurrent(false)
  Object.assign(confirmation, { open: true, title, message, label, danger })
  return new Promise(resolve => { resolveCurrent = resolve })
}
export function respond(value) {
  confirmation.open = false
  const resolve = resolveCurrent
  resolveCurrent = null
  resolve?.(value)
}
