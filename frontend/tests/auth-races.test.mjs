import test, { beforeEach } from 'node:test'
import assert from 'node:assert/strict'
import axios from 'axios'
import { createPinia, setActivePinia } from 'pinia'
import api from '../src/api/client.js'
import { sessionNotice } from '../src/stores/sessionNotice.js'
import { useAccountStore } from '../src/stores/account.js'

const values = new Map()
globalThis.localStorage = { getItem: key => values.get(key) ?? null, setItem: (key, value) => values.set(key, value), removeItem: key => values.delete(key) }
globalThis.window = new EventTarget()
window.location = { pathname: '/account/security', href: '/account/security' }
const deferred = () => { let resolve; const promise = new Promise(done => { resolve = done }); return { promise, resolve } }
const response = (config, data) => ({ config, status: 200, statusText: 'OK', headers: {}, data })
function unauthorized(config, detail = '凭证过期') { throw new axios.AxiosError('Unauthorized', 'ERR_BAD_REQUEST', config, {}, { config, status: 401, data: { detail } }) }
function signIn(name) { localStorage.setItem('harness_access', `${name}-access`); localStorage.setItem('harness_refresh', `${name}-refresh`); localStorage.setItem('harness_user', JSON.stringify({ uid: name, username: name })) }

beforeEach(() => { values.clear(); sessionNotice.value = null; window.location.href = '/account/security'; setActivePinia(createPinia()) })

test('parallel expired requests share one refresh and replay with its new token', async () => {
  signIn('alice'); let refreshes = 0
  const renewed = { access_token: 'renewed-access', refresh_token: 'renewed-refresh', user: { uid: 'alice' } }
  axios.defaults.adapter = async config => { refreshes++; await new Promise(r => setTimeout(r, 15)); return response(config, renewed) }
  api.defaults.adapter = async config => config.headers.Authorization === 'Bearer renewed-access' ? response(config, { ok: true }) : unauthorized(config)
  const results = await Promise.all([api.get('/private-one'), api.get('/private-two')])
  assert.equal(refreshes, 1); assert.ok(results.every(r => r.data.ok)); assert.equal(localStorage.getItem('harness_access'), 'renewed-access')
})

test('late refresh cannot overwrite another account after switching login', async () => {
  signIn('alice'); const entered = deferred(), release = deferred()
  api.defaults.adapter = async config => unauthorized(config)
  axios.defaults.adapter = async config => { entered.resolve(); await release.promise; return response(config, { access_token: 'alice-new', refresh_token: 'alice-new-refresh', user: { uid: 'alice' } }) }
  const pending = api.get('/private').catch(e => e); await entered.promise; signIn('bob'); release.resolve()
  assert.ok(axios.isCancel(await pending)); assert.equal(localStorage.getItem('harness_access'), 'bob-access'); assert.equal(sessionNotice.value, null)
})

test('a successful business write remains successful after same-session refresh', async () => {
  signIn('alice'); const entered = deferred(), release = deferred()
  api.defaults.adapter = async config => {
    if (config.url === '/order-progress') { entered.resolve(); await release.promise; return response(config, { committed: true }) }
    return config.headers.Authorization === 'Bearer renewed-access' ? response(config, { ok: true }) : unauthorized(config)
  }
  axios.defaults.adapter = async config => response(config, { access_token: 'renewed-access', refresh_token: 'renewed-refresh', user: { uid: 'alice' } })
  const write = api.post('/order-progress', { detail: '已完成' }); await entered.promise; await api.get('/expired'); release.resolve()
  assert.equal((await write).data.committed, true)
})

test('a late expired response replays with the already-refreshed token', async () => {
  signIn('alice'); const entered = deferred(), release = deferred(); let refreshes = 0
  api.defaults.adapter = async config => {
    if (config.headers.Authorization === 'Bearer renewed-access') return response(config, { ok: true })
    if (config.url === '/slow-expired') { entered.resolve(); await release.promise }
    return unauthorized(config)
  }
  axios.defaults.adapter = async config => { refreshes++; return response(config, { access_token: 'renewed-access', refresh_token: 'renewed-refresh', user: { uid: 'alice' } }) }
  const slow = api.get('/slow-expired'); await entered.promise; await api.get('/fast-expired'); release.resolve()
  assert.equal((await slow).data.ok, true); assert.equal(refreshes, 1)
})

test('rotation by another tab preserves in-flight writes for the same server session', async () => {
  const token = revision => `e30.${btoa(JSON.stringify({ sub: 'alice', sid: 'session-one', revision }))}.signature`
  localStorage.setItem('harness_access', token(1)); localStorage.setItem('harness_refresh', 'refresh-one')
  const entered = deferred(), release = deferred()
  api.defaults.adapter = async config => { entered.resolve(); await release.promise; return response(config, { committed: true }) }
  const write = api.post('/order-progress'); await entered.promise; localStorage.setItem('harness_access', token(2)); localStorage.setItem('harness_refresh', 'refresh-two'); release.resolve()
  assert.equal((await write).data.committed, true)
})

test('another tab winning refresh does not log this tab out', async () => {
  const token = revision => `e30.${btoa(JSON.stringify({ sub: 'alice', sid: 'shared-session', revision }))}.signature`
  localStorage.setItem('harness_access', token(1)); localStorage.setItem('harness_refresh', 'refresh-one')
  const entered = deferred(), release = deferred()
  api.defaults.adapter = async config => config.headers.Authorization === `Bearer ${token(2)}` ? response(config, { ok: true }) : unauthorized(config)
  axios.defaults.adapter = async config => { entered.resolve(); await release.promise; return unauthorized(config, '刷新凭证已失效') }
  const pending = api.get('/private'); await entered.promise
  localStorage.setItem('harness_access', token(2)); localStorage.setItem('harness_refresh', 'refresh-two'); release.resolve()
  assert.equal((await pending).data.ok, true); assert.equal(localStorage.getItem('harness_refresh'), 'refresh-two'); assert.equal(window.location.href, '/account/security')
})

test('a new login for the same user is still a different session', async () => {
  const token = sid => `e30.${btoa(JSON.stringify({ sub: 'alice', sid }))}.signature`
  localStorage.setItem('harness_access', token('previous-login')); localStorage.setItem('harness_refresh', 'refresh-one')
  const entered = deferred(), release = deferred()
  api.defaults.adapter = async config => { entered.resolve(); await release.promise; return response(config, { private: 'previous-login-data' }) }
  const pending = api.get('/private').catch(e => e); await entered.promise
  localStorage.setItem('harness_access', token('new-login')); localStorage.setItem('harness_refresh', 'refresh-two'); release.resolve()
  assert.ok(axios.isCancel(await pending)); assert.equal(localStorage.getItem('harness_access'), token('new-login'))
})

test('late rejected refresh cannot clear the newer account', async () => {
  signIn('alice'); const entered = deferred(), release = deferred()
  api.defaults.adapter = async config => unauthorized(config)
  axios.defaults.adapter = async config => { entered.resolve(); await release.promise; return unauthorized(config) }
  const pending = api.get('/private').catch(e => e); await entered.promise; signIn('bob'); release.resolve()
  assert.ok(axios.isCancel(await pending)); assert.equal(localStorage.getItem('harness_refresh'), 'bob-refresh'); assert.equal(window.location.href, '/account/security')
})

test('late revoked-session response cannot kick the newer account', async () => {
  signIn('alice'); const entered = deferred(), release = deferred()
  api.defaults.adapter = async config => { entered.resolve(); await release.promise; return unauthorized(config, { code: 'session_revoked', message: '旧登录已退出' }) }
  const pending = api.get('/private').catch(e => e); await entered.promise; signIn('bob'); release.resolve()
  assert.ok(axios.isCancel(await pending)); assert.equal(localStorage.getItem('harness_access'), 'bob-access'); assert.equal(sessionNotice.value, null)
})

test('network refresh failure preserves the current credentials for retry', async () => {
  signIn('alice'); api.defaults.adapter = async config => unauthorized(config)
  axios.defaults.adapter = async () => { throw new axios.AxiosError('Network Error', 'ERR_NETWORK') }
  await assert.rejects(api.get('/private')); assert.equal(localStorage.getItem('harness_refresh'), 'alice-refresh'); assert.equal(window.location.href, '/account/security')
})

test('revocation of the current session still clears it and shows the safety decision', async () => {
  signIn('alice'); api.defaults.adapter = async config => unauthorized(config, { code: 'session_revoked', message: '管理员已下线' })
  await assert.rejects(api.get('/private')); assert.equal(localStorage.getItem('harness_access'), null); assert.equal(sessionNotice.value.kind, 'ended')
})

test('a slow profile read cannot overwrite a newer saved profile', async () => {
  signIn('alice'); const entered = deferred(), release = deferred(), account = useAccountStore()
  api.defaults.adapter = async config => { entered.resolve(); await release.promise; return response(config, { uid: 'alice', nickname: '旧资料' }) }
  const pending = account.load(true); await entered.promise; account.update({ uid: 'alice', nickname: '刚保存的资料' }); release.resolve(); await pending
  assert.equal(account.user.nickname, '刚保存的资料')
})

test('public requests do not depend on readable browser storage', async () => {
  const get = localStorage.getItem; localStorage.getItem = () => { throw new Error('Storage unavailable') }
  try { api.defaults.adapter = async config => response(config, { items: [] }); assert.deepEqual((await api.get('/content/projects')).data.items, []) }
  finally { localStorage.getItem = get }
})
