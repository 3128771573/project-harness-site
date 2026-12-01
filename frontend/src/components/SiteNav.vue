<template>
  <header class="site-nav">
    <div class="nav-inner">
      <router-link to="/" class="brand" :aria-label="`${site.site_name} 首页`"><BrandLogo size="sm" /><span>{{ site.site_name }}</span></router-link>
      <nav ref="linksRoot" class="nav-links" aria-label="网站导航">
        <span v-show="indicator.width" class="nav-indicator" :style="{width:indicator.width+'px',transform:`translateX(${indicator.left}px)`}" aria-hidden="true" />
        <router-link v-for="item in links" :key="item.to" :to="item.to" :class="{active:isCurrent(item.to)}" @pointerenter="prefetchPublicPage(item.to)" @focus="prefetchPublicPage(item.to)">{{ item.label }}</router-link>
      </nav>
      <div class="nav-actions">
        <SiteSearch />
        <ThemeSwitcher />
        <router-link v-if="user" to="/dashboard" class="account-link" aria-label="个人空间"><span class="account-full">个人空间 →</span><span class="account-compact" aria-hidden="true">空间</span></router-link>
        <router-link v-else to="/login" class="account-link">登录</router-link>
      </div>
    </div>
  </header>
</template>
<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import BrandLogo from './BrandLogo.vue'
import ThemeSwitcher from './ThemeSwitcher.vue'
import SiteSearch from './SiteSearch.vue'
import { useSiteStore } from '../stores/site'
import { useAccountStore } from '../stores/account'
import { prefetchPublicPage } from '../utils/publicPages'
const site = useSiteStore()
const account = useAccountStore()
const route = useRoute()
const links = computed(() => [
  {to:'/',label:'首页'}, {to:'/projects',label:'作品'}, {to:'/code',label:'代码库'},
  ...(site.public_interactions_enabled ? [{to:'/demo',label:'展示'},{to:'/lookup',label:'信息查询'}] : []),
  {to:'/docs',label:'网站说明'},
])
const linksRoot = ref(null), indicator = ref({left:0,width:0})
let observer, frame, disposed = false
const isCurrent = path => path === '/' ? route.path === '/' : route.path === path || route.path.startsWith(path+'/')
function measure() {
  cancelAnimationFrame(frame)
  frame = requestAnimationFrame(() => {
    const root = linksRoot.value, active = root?.querySelector('a.active')
    if (!root || !active) { indicator.value = {left:0,width:0}; return }
    const box = active.getBoundingClientRect(), parent = root.getBoundingClientRect()
    indicator.value = {left:box.left-parent.left,width:box.width}
  })
}
watch([() => route.path, links], async () => { await nextTick(); if (!disposed) measure() })
onMounted(() => { observer = new ResizeObserver(measure); observer.observe(linksRoot.value); measure(); document.fonts?.ready.then(() => { if (!disposed) measure() }) })
onBeforeUnmount(() => { disposed = true; observer?.disconnect(); cancelAnimationFrame(frame) })
const user = computed(() => {
  // 路由变化时重新读取登录状态，包括退出后回到首页。
  void route.fullPath
  try {
    return localStorage.getItem('harness_access') ? account.user : null
  } catch { return null }
})
</script>
<style scoped>
.site-nav{position:sticky;top:0;z-index:30;padding:12px 22px 0;--nav-accent:var(--primary-color);background:linear-gradient(180deg,color-mix(in srgb,var(--bg-primary) 85%,transparent),transparent)}
.nav-inner{position:relative;max-width:1220px;min-height:66px;padding:10px 14px;margin:0 auto;display:flex;align-items:center;gap:20px;border:1px solid var(--border-color);border-radius:15px;background:color-mix(in srgb,var(--bg-card) 86%,transparent);color:var(--text-primary);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);box-shadow:inset 0 1px 0 #ffffff20,0 12px 34px -27px #0005}
.brand{display:flex;align-items:center;gap:9px;min-width:0;flex-shrink:0;color:inherit;font-size:15px;font-weight:750;letter-spacing:-.025em;text-decoration:none}
.brand>span:not(.brand-logo){max-width:150px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.brand :deep(.brand-logo){flex-shrink:0}
.brand :deep(svg>rect:first-of-type){fill:var(--nav-accent)}.brand :deep(svg>rect:not(:first-of-type)){fill:var(--site-accent-ink,var(--text-inverse))}
.nav-links{position:relative;isolation:isolate;display:flex;align-items:center;gap:2px;min-width:0;margin-left:auto}
.nav-links a{position:relative;z-index:1;display:inline-flex;align-items:center;justify-content:center;min-height:40px;padding:8px 12px;border-radius:9px;color:var(--text-secondary);font-size:12px;font-weight:550;white-space:nowrap;text-decoration:none;transition:color .16s ease,background-color .16s ease}
.nav-links a.active{color:var(--nav-accent)}
.nav-indicator{position:absolute;left:0;top:0;bottom:0;z-index:0;pointer-events:none;border-radius:9px;background:color-mix(in srgb,var(--nav-accent) 9%,var(--bg-card));box-shadow:inset 0 0 0 1px color-mix(in srgb,var(--nav-accent) 16%,transparent);transition:transform .24s var(--ease-out),width .24s var(--ease-out)}
.nav-actions{display:flex;align-items:center;gap:8px;min-width:0;flex-shrink:0}
.account-link{display:inline-flex;align-items:center;justify-content:center;min-height:40px;padding:8px 14px;border:1px solid var(--border-color);border-radius:9px;background:var(--bg-secondary);color:var(--text-primary);font-size:12px;font-weight:600;text-decoration:none;white-space:nowrap;transition:background-color .18s ease}.account-compact{display:none}
.nav-actions :deep(.theme-switcher){border:0;padding:0;gap:0;background:transparent}.nav-actions :deep(.ts-label){display:none}.nav-actions :deep(.ts-option){min-width:32px;min-height:36px;padding:7px;border-radius:8px;color:var(--text-muted)}.nav-actions :deep(.ts-option.active){background:var(--bg-secondary);box-shadow:none;color:var(--text-primary)}.nav-actions :deep(.ts-icon){width:14px;height:14px}
.site-nav :is(a,button):focus-visible{outline:2px solid var(--nav-accent);outline-offset:3px}.site-nav:has(.site-search.is-open){z-index:100}
@media(hover:hover) and (pointer:fine){.nav-links a:not(.active):hover,.account-link:hover{background:var(--bg-secondary);color:var(--text-primary)}}
@media(max-width:1180px){.nav-inner{flex-wrap:wrap;gap:4px 12px;padding:8px 12px}.brand{flex:1;min-width:0}.nav-links{order:3;flex-basis:100%;justify-content:center;margin:0;gap:6px}.nav-links a{min-height:40px;padding:7px 18px}.nav-actions{margin-left:auto}}
@media(max-width:600px){.site-nav{padding:8px 12px 0}.nav-inner{padding:6px 10px;border-radius:13px;gap:4px 8px}.brand{font-size:14px;gap:7px}.brand>span:not(.brand-logo){max-width:100px}.nav-links{gap:0;justify-content:space-around}.nav-links a{flex:1;min-height:40px;padding:7px 5px;font-size:12px}.nav-actions{gap:3px}.nav-actions :deep(.ts-option){min-width:32px;min-height:40px;padding:6px}.account-link{min-height:40px;padding:8px 11px;font-size:11px}.account-full{display:none}.account-compact{display:inline}}
@media(max-width:460px){.brand>span:not(.brand-logo){display:none}.brand{min-width:27px}}
@media(pointer:coarse){.nav-links a,.account-link{min-height:44px}.nav-actions :deep(.ts-option){min-width:44px;min-height:44px;padding:6px}}
@supports not (backdrop-filter:blur(1px)){.nav-inner{background:var(--bg-card)}}
@media(prefers-reduced-transparency:reduce){.nav-inner{backdrop-filter:none;-webkit-backdrop-filter:none;background:var(--bg-card)}}
@media(prefers-reduced-motion:reduce){.nav-links a,.nav-indicator,.account-link{transition:none}}
</style>
