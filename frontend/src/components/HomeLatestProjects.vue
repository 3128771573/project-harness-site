<template>
  <section id="recent-projects" ref="section" class="recent-projects" aria-labelledby="recent-projects-title">
    <header>
      <h2 id="recent-projects-title">最近更新</h2>
      <router-link to="/code" class="catalog-link">全部项目 <span aria-hidden="true">↗</span></router-link>
    </header>

    <p v-if="status !== 'ready'" class="recent-state" role="status">
      {{ stateText }}
      <button v-if="status === 'error'" type="button" @click="load">重试</button>
    </p>
    <ul v-else class="recent-grid">
      <li v-for="item in projects" :key="item.slug" class="recent-card">
        <router-link :to="item.to" class="recent-project-link">
          <div class="recent-preview" aria-hidden="true">
            <img v-if="item.cover && !missingCovers.has(item.cover)" :src="item.cover" alt="" loading="lazy" decoding="async" @error="missingCovers.add(item.cover)">
            <span v-else>{{ item.language || '源码' }}</span>
          </div>
          <div class="recent-copy">
            <p class="recent-meta"><span>{{ item.category || '代码项目' }}</span><span>v{{ item.latest }}</span></p>
            <h3>{{ item.title }}</h3>
            <p v-if="item.summary" class="recent-summary">{{ item.summary }}</p>
          </div>
        </router-link>
        <a v-if="site.public_interactions_enabled && item.play" :href="item.play" :aria-label="`在线试玩：${item.title}`" class="recent-play">在线试玩 <span aria-hidden="true">↗</span></a>
      </li>
    </ul>
  </section>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useSiteStore } from '../stores/site'
import { publicCode } from '../utils/codeLibrary'
import { codeProjectFeatures } from '../utils/codeProjectFeatures'

const site = useSiteStore()
const section = ref(null)
const projects = ref([])
const status = ref('loading')
const missingCovers = ref(new Set())
const stateText = computed(() => ({
  loading: '正在读取最近项目…',
  empty: '暂时没有公开项目。',
  error: '暂时无法读取项目。',
})[status.value])

let observer
let activeRequest

async function load() {
  if (activeRequest) return
  const request = new AbortController()
  activeRequest = request
  status.value = 'loading'
  const timeout = setTimeout(() => request.abort(), 7000)
  try {
    // The catalog supplies public entries in descending update order.
    const { items } = await publicCode('/catalog', { signal: request.signal })
    if (activeRequest !== request) return
    projects.value = items.slice(0, 3).map(item => ({
      ...item,
      to: `/code/${encodeURIComponent(item.slug)}`,
      ...codeProjectFeatures(item.slug, item.latest),
    }))
    status.value = projects.value.length ? 'ready' : 'empty'
  } catch {
    if (activeRequest === request) status.value = 'error'
  } finally {
    clearTimeout(timeout)
    if (activeRequest === request) activeRequest = undefined
  }
}

onMounted(() => {
  if (!('IntersectionObserver' in window)) {
    load()
    return
  }
  observer = new IntersectionObserver(entries => {
    if (!entries.some(entry => entry.isIntersecting)) return
    observer.disconnect()
    load()
  }, { rootMargin: '240px' })
  observer.observe(section.value)
})

onBeforeUnmount(() => {
  observer?.disconnect()
  const request = activeRequest
  activeRequest = undefined
  request?.abort()
})
</script>

<style scoped>
.recent-projects { max-width:1200px; margin:0 auto; padding:38px 28px 30px; scroll-margin-top:88px; }
.recent-projects header { display:flex; justify-content:space-between; align-items:end; gap:18px; margin-bottom:19px; }
.recent-projects h2 { margin:0; font-size:clamp(23px,3vw,31px); letter-spacing:-.025em; line-height:1.4; }
.catalog-link, .recent-play { color:var(--lab-accent); text-decoration:none; font-size:13px; font-weight:600; }
.catalog-link { flex-shrink:0; padding:8px 0; }
.catalog-link:hover, .recent-play:hover { text-decoration:underline; }
.recent-grid { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); list-style:none; margin:0; padding:0; gap:16px; }
.recent-card { display:flex; flex-direction:column; min-width:0; padding:5px; background:var(--lab-card); border:1px solid var(--lab-border); border-radius:15px; }
.recent-card:hover, .recent-card:focus-within { border-color:color-mix(in srgb,var(--lab-accent) 55%,var(--lab-border)); }
.recent-project-link { flex:1; min-width:0; display:block; border-radius:10px; color:var(--lab-text); text-decoration:none; }
.recent-preview { position:relative; aspect-ratio:2.35; display:grid; place-items:center; overflow:hidden; border-radius:10px; background:var(--lab-card-raised); color:var(--lab-muted); font:600 1rem var(--font-mono); }
.recent-preview img { position:absolute; inset:0; width:100%; height:100%; object-fit:cover; object-position:center 52%; }
.recent-copy { min-width:0; padding:13px 13px 15px; }
.recent-meta { display:flex; justify-content:space-between; gap:8px; margin:0; color:var(--lab-muted); font-size:11px; overflow-wrap:anywhere; }
.recent-copy h3 { font-size:clamp(15px,1.4vw,17px); line-height:1.55; overflow-wrap:anywhere; margin:5px 0 4px; }
.recent-summary { display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; overflow-wrap:anywhere; margin:0; line-height:1.65; font-size:12px; color:var(--lab-muted); }
.recent-play { align-self:flex-start; margin:0 13px 4px; padding:5px 0; }
.recent-state { display:flex; align-items:center; gap:14px; min-height:100px; margin:0; padding:14px 18px; border:1px solid var(--lab-border); border-radius:12px; background:var(--lab-card); color:var(--lab-muted); font-size:13px; }
.recent-state button { border:1px solid var(--lab-border); border-radius:6px; background:var(--lab-bg); color:var(--lab-text); padding:5px 12px; font:inherit; cursor:pointer; }
.recent-projects :is(a,button):focus-visible { outline:2px solid var(--lab-accent); outline-offset:3px; }
@media(max-width:680px) {
  .recent-projects { padding:27px 20px 24px; }
  .recent-projects header { align-items:start; gap:12px; }
  .recent-grid { grid-template-columns:1fr; gap:10px; }
  .recent-project-link { display:grid; grid-template-columns:minmax(74px,27%) minmax(0,1fr); gap:10px; align-items:stretch; }
  .recent-preview { min-height:86px; aspect-ratio:auto; }
  .recent-copy { padding:8px 8px 8px 0; }
  .recent-play { margin:0 9px 2px; min-height:35px; display:flex; align-items:center; gap:5px; }
  .catalog-link { font-size:12px; }
}
</style>
