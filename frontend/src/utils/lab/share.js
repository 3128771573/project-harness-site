// 交互实验室参数分享：base64url(UTF-8 JSON) 放在 URL fragment 中。
// 只分享白名单参数；不分享笔迹、音符、结果或任何用户内容之外的运行状态。

const MAX_FRAGMENT = 8192
const MAX_JSON_BYTES = 6144
const DANGEROUS_KEYS = new Set(['__proto__', 'prototype', 'constructor'])

function isPlainObject(value) {
  if (value === null || typeof value !== 'object' || Array.isArray(value)) return false
  const proto = Object.getPrototypeOf(value)
  return proto === Object.prototype || proto === null
}

function hasDangerousKey(value, depth = 0) {
  if (depth > 6 || value === null || typeof value !== 'object') return false
  if (Array.isArray(value)) return value.some((item) => hasDangerousKey(item, depth + 1))
  for (const key of Object.keys(value)) {
    if (DANGEROUS_KEYS.has(key)) return true
    if (hasDangerousKey(value[key], depth + 1)) return true
  }
  return false
}

function bytesToBase64Url(bytes) {
  let binary = ''
  for (let i = 0; i < bytes.length; i += 1) binary += String.fromCharCode(bytes[i])
  return btoa(binary).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '')
}

function base64UrlToBytes(text) {
  const normalized = text.replace(/-/g, '+').replace(/_/g, '/')
  const padded = normalized + '='.repeat((4 - (normalized.length % 4)) % 4)
  const binary = atob(padded)
  const bytes = new Uint8Array(binary.length)
  for (let i = 0; i < binary.length; i += 1) bytes[i] = binary.charCodeAt(i)
  return bytes
}

/** 把实验配置编码成 `#lab=...` 片段。 */
export function encodeFragment(lab, config, version = 1) {
  const payload = JSON.stringify({ v: version, lab, config })
  const bytes = new TextEncoder().encode(payload)
  if (bytes.length > MAX_JSON_BYTES) throw new Error('参数过多，无法生成链接')
  const fragment = `#lab=${bytesToBase64Url(bytes)}`
  if (fragment.length > MAX_FRAGMENT) throw new Error('参数过长，无法生成链接')
  return fragment
}

/** 生成完整分享地址（同源，不含站点域名之外的资源请求）。 */
export function buildShareUrl(lab, config) {
  const path = `/demo/${lab}`
  const origin = typeof location !== 'undefined' ? location.origin : ''
  return `${origin}${path}${encodeFragment(lab, config)}`
}

/**
 * 解析并校验 fragment。
 * @param {string} hash location.hash 或完整链接
 * @param {string} lab 当前实验标识
 * @param {(config: object) => {ok: boolean, value?: object, message?: string}} validate
 */
export function decodeFragment(hash, lab, validate) {
  const invalid = (message) => ({ ok: false, message })
  if (typeof hash !== 'string' || !hash) return invalid('没有参数')
  let fragment = hash
  if (!fragment.startsWith('#')) {
    const index = fragment.indexOf('#')
    if (index < 0) return invalid('没有参数')
    fragment = fragment.slice(index)
  }
  if (fragment.length > MAX_FRAGMENT) return invalid('参数过长')
  if (!fragment.startsWith('#lab=')) return invalid('不是实验参数')
  const encoded = fragment.slice(5)
  if (!/^[A-Za-z0-9_-]+$/.test(encoded)) return invalid('编码不合法')

  let payload
  try {
    const bytes = base64UrlToBytes(encoded)
    if (bytes.length > MAX_JSON_BYTES) return invalid('参数过大')
    const json = new TextDecoder('utf-8', { fatal: true }).decode(bytes)
    if (new TextEncoder().encode(json).length > MAX_JSON_BYTES) return invalid('参数过大')
    payload = JSON.parse(json)
  } catch {
    return invalid('无法解码')
  }

  if (!isPlainObject(payload)) return invalid('结构不合法')
  if (hasDangerousKey(payload)) return invalid('包含不安全的字段')
  const keys = Object.keys(payload).sort()
  if (keys.join(',') !== 'config,lab,v') return invalid('字段不匹配')
  if (payload.v !== 1) return invalid('版本不支持')
  if (payload.lab !== lab) return invalid('实验不匹配')
  if (!isPlainObject(payload.config)) return invalid('配置结构不合法')

  let result
  try {
    result = validate(payload.config)
  } catch {
    return invalid('配置校验失败')
  }
  if (!result || result.ok !== true) {
    return invalid(result?.message || '配置不合法')
  }
  return { ok: true, config: result.value }
}

/** 读取参数后的统一提示文案。 */
export const SHARE_INVALID_HINT = '参数链接无效，已使用默认场景'

/** 复制文本，返回是否成功；失败时调用方展示可手动复制的文本。 */
export async function copyText(text) {
  try {
    if (!navigator.clipboard?.writeText) return { ok: false, text }
    await navigator.clipboard.writeText(text)
    return { ok: true, text }
  } catch {
    return { ok: false, text }
  }
}

export const SHARE_LIMITS = { MAX_FRAGMENT, MAX_JSON_BYTES }
