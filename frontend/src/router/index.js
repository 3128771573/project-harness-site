import { createRouter, createWebHistory, isNavigationFailure, NavigationFailureType } from 'vue-router'
import { pageAnalyticsAllowed } from '../composables/usePrivacyPreferences'
import { startNavigation, finishNavigation, failNavigation } from '../composables/useNavigationFeedback'
import { useSiteStore } from '../stores/site'
import { updatePageMetadata } from '../utils/pageMetadata'
import { publicPages } from '../utils/publicPages'

function legacyLookup(to, confirmation = false) {
  const params = new URLSearchParams(to.hash.slice(1))
  if (params.has('order') && !params.has('ref')) params.set('ref', params.get('order'))
  params.delete('order')
  return { path: confirmation ? '/lookup/confirm' : '/lookup', hash: params.toString() ? '#' + params.toString() : '', query: to.query }
}

const routes = [
  {path:'/orders',redirect:to=>legacyLookup(to)},
  {path:'/orders/receipt',redirect:to=>legacyLookup(to,true)},
  {path:'/order-workspace/:id?',redirect:to=>({path:'/records'+(to.params.id?'/'+encodeURIComponent(to.params.id):''),query:to.query,hash:to.hash})},
  {path:'/admin/orders/:id?',redirect:to=>({path:'/records'+(to.params.id?'/'+encodeURIComponent(to.params.id):''),query:to.query,hash:to.hash})},
  { path: '/', name: 'home', component: publicPages['/'] },
  { path: '/demo', name: 'showcase', component: publicPages['/demo'] },
  { path: '/demo/gravity', name: 'lab-gravity', component: () => import('../views/lab/GravityView.vue') },
  { path: '/demo/ink', name: 'lab-ink', component: () => import('../views/lab/InkView.vue') },
  { path: '/demo/kaleidoscope', name: 'lab-kaleidoscope', component: () => import('../views/lab/KaleidoscopeView.vue') },
  { path: '/demo/sound', name: 'lab-sound', component: () => import('../views/lab/SoundView.vue') },
  { path: '/demo/clock', name: 'lab-clock', component: () => import('../views/lab/ClockView.vue') },
  { path: '/demo/wheel', name: 'lab-wheel', component: () => import('../views/lab/WheelView.vue') },
  { path: '/docs', name: 'about', component: publicPages['/docs'] },
  { path: '/projects', name: 'projects', component: publicPages['/projects'] },
  { path: '/code', name: 'code-library', component: () => import('../views/CodeLibraryView.vue') },
  { path: '/practice/marx', name: 'marx-practice', component: () => import('../views/MarxPracticeView.vue') },
  { path: '/code/:slug', name: 'code-detail', component: () => import('../views/CodeDetailView.vue') },
  { path: '/projects/:slug', name: 'project', component: () => import('../views/ProjectDetailView.vue') },
  { path: '/privacy', name: 'privacy', component: publicPages['/privacy'] },
  { path: '/status', name: 'status', beforeEnter: to => { window.location.replace('https://status.platformharness.ltd/' + to.fullPath.slice('/status'.length).replace(/^\//, '')); return false } },
  {path:'/lookup/confirm',name:'lookup-confirmation',component:()=>import('../views/LookupConfirmView.vue')},
  {path:'/records',component:()=>import('../layouts/RecordWorkspaceLayout.vue'),meta:{requiresAuth:true,requiresAdmin:true,requiresSuperAdmin:true},children:[{path:'',component:()=>import('../views/admin/AdminRecordsView.vue')},{path:':id',component:()=>import('../views/admin/AdminRecordDetailView.vue')}]},
  {path:'/lookup',name:'lookup',component:()=>import('../views/LookupView.vue')},
  { path: '/login', name: 'login', component: () => import('../views/LoginView.vue') },
  { path: '/dashboard', component: () => import('../views/DashboardView.vue'), meta: { requiresAuth: true } },
  { path: '/account/security', component: () => import('../views/AccountSecurityView.vue'), meta: { requiresAuth: true } },
  { path: '/settings', component: () => import('../views/SettingsView.vue'), meta: { requiresAuth: true } },
  {
    path: '/admin', component: () => import('../layouts/AdminLayout.vue'),
    meta: { requiresAuth: true, requiresAdmin: true },
    children: [
      { path: '', redirect: '/admin/website' },
      { path: 'website', component: () => import('../views/admin/AdminWebsiteView.vue') },
      { path: 'announcements', component: () => import('../views/admin/AdminAnnouncementsView.vue') },
      { path: 'maintenance', component: () => import('../views/admin/AdminMaintenanceView.vue'), meta: { requiresSuperAdmin: true } },
      { path: 'dashboard', component: () => import('../views/admin/AdminDashboardView.vue') },
      { path: 'projects', component: () => import('../views/admin/AdminProjectsView.vue'), meta: { requiresSuperAdmin: true } },
      { path: 'code', component: () => import('../views/admin/AdminCodeView.vue'), meta: { requiresSuperAdmin: true } },
      { path: 'users', component: () => import('../views/admin/AdminUsersView.vue') },
      { path: 'roles', component: () => import('../views/admin/AdminRolesView.vue') },
      { path: 'system', component: () => import('../views/admin/AdminSystemView.vue') },
      { path: 'audit', component: () => import('../views/admin/AdminAuditView.vue') },
      { path: 'sessions', component: () => import('../views/admin/AdminSessionsView.vue'), meta: { requiresSuperAdmin: true } },
      { path: 'security', component: () => import('../views/admin/AdminSecurityView.vue') },
      { path: 'visits', component: () => import('../views/admin/AdminVisitsView.vue') },
      { path: 'analytics', component: () => import('../views/admin/AdminAnalyticsView.vue') },
      { path: 'settings', component: () => import('../views/admin/AdminSettingsView.vue') },
      { path: 'appearance', component: () => import('../views/admin/AdminAppearanceView.vue'), meta:{requiresSuperAdmin:true} },
    ],
  },
  { path: '/:pathMatch(.*)*', name: 'not-found', component: () => import('../views/NotFoundView.vue') },
]
const router = createRouter({ history: createWebHistory(), routes,
  scrollBehavior(to, from, savedPosition) {
    if (savedPosition) return { ...savedPosition, behavior: 'instant' }
    if (to.hash && !to.path.startsWith('/demo/')) {
      try {
        const target = document.getElementById(decodeURIComponent(to.hash.slice(1)))
        if (target) return { el: target, top: 110, behavior: to.path === from.path && !matchMedia('(prefers-reduced-motion: reduce)').matches ? 'smooth' : 'instant' }
      } catch { /* Invalid fragment */ }
    }
    if (to.path !== from.path) return { top: 0, behavior: 'instant' }
  },
})
router.beforeEach(async (to) => {
  startNavigation(to)
  if (to.path === '/demo' || to.path.startsWith('/demo/') || to.path === '/lookup' || to.path.startsWith('/lookup/')) {
    const site = useSiteStore()
    await site.load({ maxAge: 15000 })
    if (!site.public_interactions_enabled) return { path:'/' }
  }
  let token = null
  try { token = localStorage.getItem('harness_access') } catch { /* Public pages also work without browser storage. */ }
  if (to.meta.requiresAuth && !token) return { name:'login', query:{redirect:to.fullPath} }
  if (to.meta.requiresAdmin) {
    let user
    try { user = JSON.parse(localStorage.getItem('harness_user') || 'null') } catch { user = null }
    if (!['admin', 'super_admin'].includes(user?.role)) return '/dashboard'
    if (to.meta.requiresSuperAdmin && user?.role !== 'super_admin') return '/admin/dashboard'
  }
  if (to.name === 'login' && token) return '/dashboard'
})
router.afterEach((to, from, failure) => {
  finishNavigation(to, isNavigationFailure(failure, NavigationFailureType.duplicated))
  if (!failure) updatePageMetadata(to.path,useSiteStore().site_name)
  if (!pageAnalyticsAllowed.value || failure || to.path.startsWith('/admin') || (from.matched.length && to.path === from.path)) return
  let referer = null
  try {
    const value = new URL(from.matched.length ? `${location.origin}${from.path}` : document.referrer)
    if (['http:', 'https:'].includes(value.protocol)) referer = `${value.origin}${value.pathname}`.slice(0, 512)
  } catch { /* 无来源或损坏来源按未知处理 */ }
  fetch('/api/v1/system/visit', {
    method: 'POST', keepalive: true,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ path: to.path, referer }),
  }).catch(() => {})
})
router.onError(failNavigation)
export default router
