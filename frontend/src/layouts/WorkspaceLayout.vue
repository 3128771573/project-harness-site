<template>
  <div class="workspace-shell" :class="{ 'drawer-open': menuOpen }">
    <button v-if="menuOpen" class="drawer-backdrop" aria-label="关闭导航菜单" @click="closeMenu"></button>
    <aside ref="navigation" id="workspace-navigation" class="workspace-sidebar" :inert="mobile && !menuOpen">
      <router-link to="/" class="workspace-brand"><BrandLogo size="sm" /><span>{{ site.site_name }}<small>{{ mode === 'admin' ? 'WEBSITE CONSOLE' : 'PERSONAL WORKSPACE' }}</small></span></router-link>
      <button v-if="mobile" class="drawer-close" type="button" aria-label="关闭导航菜单" @click="closeMenu"><AppIcon name="close" /></button>
      <router-link v-if="account.isSuperAdmin" to="/records" class="workspace-order-entry">订单工作台 <span>↗</span></router-link><div class="workspace-switch"><router-link to="/dashboard" :class="{ selected: mode === 'personal' }">个人空间</router-link><router-link v-if="account.isAdmin" to="/admin/website" :class="{ selected: mode === 'admin' }">管理后台</router-link></div>
      <nav aria-label="工作区导航"><template v-for="group in groups" :key="group.label"><div class="nav-group-label">{{ group.label }}</div><router-link v-for="item in group.items" :key="item.to" :to="item.to" class="workspace-nav-item" active-class="selected"><AppIcon :name="item.icon" /><span>{{ item.label }}</span><span v-if="route.path === item.to" class="nav-indicator"></span></router-link></template></nav>
      <div class="sidebar-bottom"><router-link to="/" class="workspace-nav-item"><AppIcon name="globe" /><span>返回网站首页</span><AppIcon class="external-arrow" name="arrow" /></router-link><div class="sidebar-theme"><span>外观</span><ThemeSwitcher /></div><button class="sidebar-account" type="button" @click="router.push('/settings')"><img v-if="account.user?.avatar" :src="account.user.avatar" @error="useAvatarFallback" alt="" /><span v-else class="workspace-avatar">{{ initial(account.name) }}</span><span class="account-copy"><b>{{ account.name }}</b><small>{{ account.roleLabel }}</small></span><AppIcon name="settings" /></button><button type="button" class="workspace-logout" :disabled="loggingOut" @click="logout"><AppIcon name="logout" />{{ loggingOut ? '正在退出…' : '退出登录' }}</button></div>
    </aside>
    <div class="workspace-body" :inert="mobile && menuOpen">
      <header class="workspace-topbar"><div class="breadcrumb"><button ref="menuButton" class="menu-toggle" type="button" :aria-expanded="menuOpen" aria-controls="workspace-navigation" aria-label="打开导航菜单" @click="menuOpen = !menuOpen"><AppIcon name="menu" /></button><span>{{ mode === 'admin' ? '管理后台' : '个人空间' }}</span><AppIcon name="chevron" /><strong>{{ pageLabel }}</strong></div><router-link :to="mode === 'admin' ? '/' : '/demo'" class="topbar-link">{{ mode === 'admin' ? '查看网站' : '探索展示' }} <AppIcon name="arrow" /></router-link></header>
      <main id="workspace-main" class="workspace-main" tabindex="-1"><slot /></main>
    </div>
  </div>
</template>
<script setup>
import { useAvatarFallback } from '../utils/avatarFallback'
import { computed, nextTick, onMounted, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import BrandLogo from '../components/BrandLogo.vue'
import AppIcon from '../components/AppIcon.vue'
import ThemeSwitcher from '../components/ThemeSwitcher.vue'
import { useSiteStore } from '../stores/site'
import { useAccountStore } from '../stores/account'
import { logoutSession } from '../utils/session'
import { initial } from '../utils/format'
const props = defineProps({ mode: { type: String, default: 'personal' } })
const route = useRoute(), router = useRouter(), site = useSiteStore(), account = useAccountStore()
const menuOpen = ref(false), mobile = ref(false), loggingOut = ref(false), menuButton = ref(null), navigation = ref(null)
const personal = [{ label: '我的工作区', items: [{ to:'/dashboard', label:'空间概览', icon:'grid' }, { to:'/settings', label:'账号设置', icon:'user' }, {to:'/account/security',label:'登录安全',icon:'shield'}] }, { label:'发现', items:[{to:'/projects',label:'作品集',icon:'layers'},{to:'/demo',label:'展示与实验',icon:'activity'},{to:'/docs',label:'网站说明',icon:'file'}] }]
const admin = [{label:'网站管理',items:[{to:'/admin/website',label:'网站管理',icon:'globe'},{to:'/admin/announcements',label:'首页公告',icon:'file'},{to:'/admin/maintenance',label:'维护与访问',icon:'shield',super:true},{to:'/admin/settings',label:'站点资料',icon:'settings'},{to:'/admin/appearance',label:'外观设置',icon:'sun',super:true}]},{label:'工作台',items:[{to:'/admin/dashboard',label:'运行概览',icon:'grid'}]},{label:'内容',items:[{to:'/admin/projects',label:'作品管理',icon:'layers'},{to:'/admin/code',label:'代码库管理',icon:'file',super:true}]},{label:'账号与权限',items:[{to:'/admin/users',label:'用户管理',icon:'users'},{to:'/admin/roles',label:'角色权限',icon:'shield'}]},{label:'运行与记录',items:[{to:'/admin/system',label:'系统监控',icon:'monitor'},{to:'/admin/analytics',label:'流量概览',icon:'activity'},{to:'/admin/visits',label:'访问记录',icon:'globe'},{to:'/admin/sessions',label:'会话与安全',icon:'shield',super:true},{to:'/admin/security',label:'登录记录',icon:'lock'},{to:'/admin/audit',label:'审计日志',icon:'file'}]}]
const groups = computed(() => props.mode === 'admin' ? admin.filter(group => group.label !== '内容' || account.isSuperAdmin).map(group=>({...group,items:group.items.filter(item=>!item.super||account.isSuperAdmin)})) : personal)
const pageLabel = computed(() => groups.value.flatMap(g => g.items).find(i => i.to === route.path)?.label || '工作区')
const mq = window.matchMedia('(max-width: 820px)')
function syncMobile() { mobile.value = mq.matches; if (!mq.matches) menuOpen.value = false }
function escapeMenu(event) {
  if (!menuOpen.value) return
  if (event.key === 'Escape') { event.preventDefault(); closeMenu() }
  if (event.key === 'Tab') {
    const targets = navigation.value?.querySelectorAll('a[href],button:not([disabled])')
    if (!targets?.length) return
    if (event.shiftKey && document.activeElement === targets[0]) { event.preventDefault(); targets[targets.length - 1].focus() }
    else if (!event.shiftKey && document.activeElement === targets[targets.length - 1]) { event.preventDefault(); targets[0].focus() }
  }
}
let previousOverflow = null
function restoreScroll() {
  if (previousOverflow !== null) { document.body.style.overflow = previousOverflow; previousOverflow = null }
}
async function closeMenu() {
  menuOpen.value = false
  await nextTick()
  menuButton.value?.focus()
}
watch(menuOpen, async open => {
  if (open) {
    previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    await nextTick()
    if (menuOpen.value) navigation.value?.querySelector('a[href]')?.focus()
  } else restoreScroll()
})
watch(() => route.fullPath, async () => { const fromDrawer = menuOpen.value; menuOpen.value = false; if (fromDrawer) { await nextTick(); document.getElementById('workspace-main')?.focus() } })
onMounted(() => { syncMobile(); mq.addEventListener('change',syncMobile); window.addEventListener('keydown',escapeMenu); account.load().catch(() => {}) })
onBeforeUnmount(() => { restoreScroll(); mq.removeEventListener('change',syncMobile); window.removeEventListener('keydown',escapeMenu) })
async function logout() { if (loggingOut.value) return; loggingOut.value = true; await logoutSession(); account.clear(); await router.push('/login') }
</script>
<style scoped src="../assets/workspace.css"></style>
