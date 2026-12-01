import { defineStore } from 'pinia'

function savedUser() {
  try { return localStorage.getItem('harness_access') ? JSON.parse(localStorage.getItem('harness_user') || 'null') : null } catch { return null }
}
function access() { try { return localStorage.getItem('harness_access') } catch { return null } }
let inFlight = null, revision = 0
export const useAccountStore = defineStore('account', {
  state: () => ({ user: savedUser(), loaded: false }),
  getters: {
    name: state => state.user?.nickname || state.user?.username || '我的账号',
    isAdmin: state => ['admin', 'super_admin'].includes(state.user?.role),
    isSuperAdmin: state => state.user?.role === 'super_admin',
    roleLabel: state => ({ user: '普通用户', admin: '管理员', super_admin: '超级管理员' }[state.user?.role] || '账号'),
  },
  actions: {
    update(user) { revision++; this.user = user; this.loaded = true; localStorage.setItem('harness_user', JSON.stringify(user)) },
    sync() { revision++; this.user = savedUser(); this.loaded = false },
    async load(force = false) {
      if (this.loaded && !force) return this.user
      const token = access(), version = revision
      if (!inFlight || inFlight.token !== token) {
        const task = { token, promise: null }
        task.promise = import('../api/client').then(({ default: api }) => api.get('/user/profile')).then(({ data }) => {
          if (token !== access() || version !== revision) return this.user
          this.update(data); return data
        }).finally(() => { if (inFlight === task) inFlight = null })
        inFlight = task
      }
      return inFlight.promise
    },
    clear() { revision++; this.user = null; this.loaded = false },
  },
})
