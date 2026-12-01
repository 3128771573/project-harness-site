/** 后台页面共用的格式化工具（时间/数字/字节/时长/百分比）。 */

const dateTimeFormatter = new Intl.DateTimeFormat('sv-SE', { timeZone:'Asia/Shanghai', year:'numeric', month:'2-digit', day:'2-digit', hour:'2-digit', minute:'2-digit', second:'2-digit', hourCycle:'h23' })
const dateFormatter = new Intl.DateTimeFormat('sv-SE', { timeZone:'Asia/Shanghai', year:'numeric', month:'2-digit', day:'2-digit' })
const clockFormatter = new Intl.DateTimeFormat('en-GB', { timeZone:'Asia/Shanghai', hour:'2-digit', minute:'2-digit', second:'2-digit', hourCycle:'h23' })
function validDate(value) { const date = value ? new Date(value) : null; return date && !Number.isNaN(date.getTime()) ? date : null }
export function fmtDateTime(value) { const date = validDate(value); return date ? dateTimeFormatter.format(date) : '—' }
export function fmtDate(value) { const date = validDate(value); return date ? dateFormatter.format(date) : '—' }
export function fmtTimeShort(value) { const date = validDate(value); return date ? clockFormatter.format(date) : '—' }

export function fmtNumber(value) {
  const n = Number(value)
  if (Number.isNaN(n)) return '—'
  return n.toLocaleString('zh-CN')
}

export function fmtBytes(bytes) {
  const n = Number(bytes)
  if (!Number.isFinite(n) || n < 0) return '—'
  const units = ['B', 'KB', 'MB', 'GB', 'TB']
  let v = n
  let i = 0
  while (v >= 1024 && i < units.length - 1) {
    v /= 1024
    i += 1
  }
  return `${v.toFixed(i === 0 ? 0 : 1)} ${units[i]}`
}

export function fmtDuration(seconds) {
  const n = Math.floor(Number(seconds))
  if (!Number.isFinite(n) || n < 0) return '—'
  const days = Math.floor(n / 86400)
  const hours = Math.floor((n % 86400) / 3600)
  const minutes = Math.floor((n % 3600) / 60)
  if (days > 0) return `${days} 天 ${hours} 小时`
  if (hours > 0) return `${hours} 小时 ${minutes} 分`
  return `${minutes} 分`
}

export function fmtPercent(value, digits = 1) {
  const n = Number(value)
  if (!Number.isFinite(n)) return '—'
  return `${n.toFixed(digits)}%`
}

export function shortUid(uid) {
  return uid ? `${String(uid).slice(0, 8)}…` : ''
}

export function initial(name) {
  return (name || '?').slice(0, 1).toUpperCase()
}

export function relativeFromNow(date) {
  if (!date) return ''
  const diff = Math.max(0, Math.round((Date.now() - new Date(date).getTime()) / 1000))
  if (diff < 5) return '刚刚'
  if (diff < 60) return `${diff} 秒前`
  if (diff < 3600) return `${Math.floor(diff / 60)} 分钟前`
  return `${Math.floor(diff / 3600)} 小时前`
}

export function roleClass(role) {
  return ['user', 'admin', 'super_admin'].includes(role) ? role : 'user'
}

export function roleLabel(role) {
  return { user:'普通用户', admin:'管理员', super_admin:'超级管理员' }[role] || '未分配'
}
