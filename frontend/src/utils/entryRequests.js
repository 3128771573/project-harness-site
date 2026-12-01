// One-shot in-memory requests. No stored permission decision or cached credentials.
const pending = new Map()
const AVAILABILITY = '/api/v1/system/availability'
const SITE = '/api/v1/system/site'
async function json(path, options) {
  const response = await fetch(path, options)
  if (!response.ok) throw new Error('Request unavailable')
  return response.json()
}
function authorization(options) { return new Headers(options?.headers).get('Authorization') || '' }
function warm(path, headers) {
  const controller = new AbortController(), options = {headers, cache:'no-store', signal:controller.signal}
  const record = {controller, authorization:authorization(options), started:Date.now()}
  const timeout = setTimeout(() => controller.abort(), 8000)
  record.promise = json(path, options).then(data => ({data}), error => ({error})).finally(() => clearTimeout(timeout))
  record.expiry = setTimeout(() => { if (pending.get(path) === record) { pending.delete(path); controller.abort() } }, 10000)
  pending.set(path, record)
}
export function warmEntryRequests() {
  let access = ''
  try { access = localStorage.getItem('harness_access') || '' } catch { /* Storage may be unavailable. */ }
  if (!pending.has(AVAILABILITY)) warm(AVAILABILITY, access ? {Authorization:`Bearer ${access}`} : {})
  if (!pending.has(SITE)) warm(SITE, {})
}
export async function entryJson(path, options = {}) {
  const record = pending.get(path)
  if (!record) return json(path, options)
  pending.delete(path); clearTimeout(record.expiry)
  if (record.authorization !== authorization(options) || Date.now() - record.started >= 10000) {
    record.controller.abort()
    return json(path, options)
  }
  const abort = () => record.controller.abort()
  options.signal?.addEventListener('abort', abort, {once:true})
  if (options.signal?.aborted) abort()
  try {
    const result = await record.promise
    if (options.signal?.aborted) throw new DOMException('Aborted', 'AbortError')
    if (result.error) throw result.error
    return result.data
  } finally { options.signal?.removeEventListener('abort', abort) }
}
