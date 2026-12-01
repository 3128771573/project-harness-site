import { defineStore } from 'pinia'
import { updatePageMetadata } from '../utils/pageMetadata'
import { setSiteAppearance, backgroundPath } from '../utils/siteAppearance'
import { entryJson } from '../utils/entryRequests'
let requestSequence = 0
const pendingLoads = new WeakMap()
const loadedAt = new WeakMap()

export const useSiteStore = defineStore('site', {
  state: () => ({ site_name: 'Harness', site_description: '个人自用网站，用于个人资料整理与日常使用。', icp_number: '', police_record_number: '', police_record_icon: '', operator_name: '', contact_email: '', github_url: '', accent_color:'', home_background:'', public_interactions_enabled: false, log_retention: null, loading: false, loadError: false }),
  actions: {
    load({ maxAge = 0 } = {}) {
      if (pendingLoads.has(this)) return pendingLoads.get(this)
      if (maxAge > 0 && Date.now() - (loadedAt.get(this) || 0) < maxAge) return Promise.resolve()
      const request = this.fetchSite()
      pendingLoads.set(this, request)
      request.finally(() => { if (pendingLoads.get(this) === request) pendingLoads.delete(this) })
      return request
    },
    async fetchSite() {
      const sequence = ++requestSequence
      const controller = new AbortController()
      const timeout = setTimeout(() => controller.abort(), 8000)
      this.loading = true
      this.loadError = false
      try {
        const data = await entryJson('/api/v1/system/site', { cache:'no-store', signal:controller.signal })
        if (sequence === requestSequence) { this.update({ ...data, public_interactions_enabled:data.public_interactions_enabled === true }); loadedAt.set(this, Date.now()) }
      } catch { if (sequence === requestSequence) { loadedAt.delete(this); this.loadError = true; this.public_interactions_enabled = false } }
      finally { clearTimeout(timeout); if (sequence === requestSequence) this.loading = false }
    },
    update(data) {
      if (typeof data.public_interactions_enabled === 'boolean') this.public_interactions_enabled = data.public_interactions_enabled
      for (const key of ['site_name', 'site_description', 'icp_number', 'police_record_number', 'police_record_icon', 'operator_name', 'contact_email', 'github_url']) {
        if (typeof data[key] === 'string') this[key] = data[key]
      }
      const policy = data.log_retention
      if (policy && ['page_days', 'security_days', 'login_days', 'audit_days'].every(key => Number.isInteger(policy[key]) && policy[key] >= 0) && typeof policy.page_enabled === 'boolean') {
        this.log_retention = { ...policy }
      }
      if ('accent_color' in data) { this.accent_color = /^#[a-f0-9]{6}$/i.test(data.accent_color || '') ? data.accent_color : ''; setSiteAppearance(this.accent_color) }
      if ('home_background' in data) this.home_background = backgroundPath(data.home_background)
      updatePageMetadata(undefined,this.site_name)
    },
  },
})
