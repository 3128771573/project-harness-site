<template>
  <MaintenanceBoundary><div :class="{ 'public-shell': publicNavigation, 'code-shell': codeNavigation }"><SiteNav v-if="publicNavigation" /><CodeNav v-if="codeNavigation" /><router-view /><SiteFooter v-if="!codeNavigation && route.name !== 'marx-practice' && !route.path.startsWith('/admin') && !route.path.startsWith('/lookup') && !route.path.startsWith('/records')" /></div></MaintenanceBoundary>
  <ToastHost />
  <ConfirmHost />
  <SessionGuard />
  <NavigationFeedback />
</template>
<script setup>
import { computed, defineAsyncComponent, onMounted, onBeforeUnmount, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
const route = useRoute()
const router = useRouter()
import SiteFooter from './components/SiteFooter.vue'
import SiteNav from './components/SiteNav.vue'
import ToastHost from './components/ToastHost.vue'
import ConfirmHost from './components/ConfirmHost.vue'
import SessionGuard from './components/SessionGuard.vue'
import MaintenanceBoundary from './components/MaintenanceBoundary.vue'
import NavigationFeedback from './components/NavigationFeedback.vue'
import { useSiteStore } from './stores/site'
import { useAccountStore } from './stores/account'
const site = useSiteStore()
const account = useAccountStore()
const CodeNav=defineAsyncComponent(()=>import('./components/code/CodeNav.vue'))
const codeNavigation=computed(()=>['code-library','code-detail'].includes(route.name))
const publicNavigation = computed(() => ['home', 'projects', 'project', 'about', 'privacy', 'showcase', 'not-found'].includes(route.name) || String(route.name).startsWith('lab-'))
let featureTimer
function refreshSite() { if (!document.hidden) site.load() }
watch(() => site.public_interactions_enabled, enabled => {
  if (!enabled && /^\/(demo|lookup)(\/|$)/.test(route.path)) router.replace('/')
})
function authChanged() { account.sync() }
function storageChanged(event) { if (event.key === null || ['harness_access', 'harness_user'].includes(event.key)) authChanged() }
onMounted(() => {
  site.load({ maxAge: 15000 })
  featureTimer = setInterval(refreshSite, 30000)
  document.addEventListener('visibilitychange', refreshSite)
  window.addEventListener('storage', storageChanged)
  window.addEventListener('harness-auth-change', authChanged)
  window.addEventListener('harness-auth-ended', authChanged)
})
onBeforeUnmount(() => {
  clearInterval(featureTimer)
  document.removeEventListener('visibilitychange', refreshSite)
  window.removeEventListener('storage', storageChanged)
  window.removeEventListener('harness-auth-change', authChanged)
  window.removeEventListener('harness-auth-ended', authChanged)
})
</script>
