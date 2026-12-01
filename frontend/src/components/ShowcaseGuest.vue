<template>
  <article ref="root" class="guest-card" @pointerenter="hover" @pointerleave="leave" @focusin="focus" @focusout="blur" @keydown.esc="stop">
    <a class="guest-link" :href="href" target="_blank" rel="noopener noreferrer" :aria-label="`${title}，在新标签页打开`">
      <div class="guest-visual" :class="{ ready }">
        <img :src="poster" :alt="description" width="1104" height="572" loading="lazy" decoding="async" />
        <iframe v-if="active === href" ref="frame" :src="`${href}?preview=1`" :title="`${title}的动态预览`" tabindex="-1" aria-hidden="true" sandbox="allow-scripts" referrerpolicy="no-referrer" />
      </div>
      <div class="guest-body">
        <span class="guest-kicker">{{ kicker }}</span>
        <h2>{{ title }} <span aria-hidden="true">↗</span></h2>
        <p>{{ summary }}</p>
        <span class="guest-open">{{ action }} <small>新标签页{{ webgl ? ' · WebGL' : '' }}</small><span aria-hidden="true">→</span></span>
      </div>
    </a>
    <button class="guest-preview-toggle" :aria-pressed="active === href" :aria-label="`${active === href ? '停止' : '播放'}${title}动态预览`" @click="toggle">
      <span aria-hidden="true">{{ active === href ? 'Ⅱ' : '▷' }}</span>{{ active === href ? (ready ? '停止预览' : '正在准备…') : '动态预览' }}
    </button>
    <span class="guest-status" role="status">{{ error }}</span>
  </article>
</template>

<script>
import { shallowRef } from 'vue'
// At most one live scene exists across all guest cards.
const active = shallowRef(null)
</script>
<script setup>
import { ref, onMounted, onBeforeUnmount, watch } from 'vue'
const props = defineProps({ href: String, poster: String, title: String, description: String, summary: String, action: String, kicker: String, webgl: Boolean })
const root = ref(null), frame = ref(null), ready = ref(false), error = ref('')
let delay, timeout, observer, pinned = false, visible = true, motion, connection
function clearTimers() { clearTimeout(delay); clearTimeout(timeout) }
function stop() {
  clearTimers(); pinned = false; ready.value = false
  if (active.value === props.href) active.value = null
}
function start(manual = false) {
  if (!visible || document.hidden || active.value === props.href) return
  if (!manual && (motion?.matches || connection?.saveData)) return
  clearTimers(); ready.value = false; error.value = ''; active.value = props.href
  timeout = setTimeout(() => { stop(); error.value = '动态预览暂不可用，可以打开完整页面。' }, 10000)
}
function hover(event) {
  if (event.pointerType !== 'mouse') return
  clearTimeout(delay); delay = setTimeout(() => start(), 250)
}
function leave() { clearTimeout(delay); if (!pinned && !root.value?.contains(document.activeElement)) stop() }
function focus(event) { if (event.target.closest('a') && !root.value?.contains(event.relatedTarget)) start() }
function blur(event) { if (!pinned && !root.value?.contains(event.relatedTarget)) stop() }
function toggle() { if (active.value === props.href) stop(); else { start(true); pinned = true } }
function message(event) {
  if (active.value !== props.href || event.source !== frame.value?.contentWindow) return
  if (event.data?.type === 'harness-preview-ready') { ready.value = true; clearTimeout(timeout) }
  if (event.data?.type === 'harness-preview-error') { stop(); error.value = '设备暂不支持动态预览，可以打开完整页面。' }
}
function hidden() { if (document.hidden) stop() }
watch(active, value => { if (value !== props.href) { clearTimers(); ready.value = false; pinned = false } })
onMounted(() => {
  motion = matchMedia('(prefers-reduced-motion: reduce)'); connection = navigator.connection
  motion.addEventListener('change', stop)
  window.addEventListener('message', message); document.addEventListener('visibilitychange', hidden)
  observer = new IntersectionObserver(entries => { visible = entries[0].isIntersecting; if (!visible) stop() }, { threshold: .1 })
  observer.observe(root.value)
})
onBeforeUnmount(() => {
  stop(); observer?.disconnect(); motion?.removeEventListener('change', stop)
  window.removeEventListener('message', message); document.removeEventListener('visibilitychange', hidden)
})
</script>

<style scoped>
.guest-card{position:relative;border:1px solid var(--border-color);border-radius:20px;background:var(--bg-card);overflow:hidden;margin-top:20px;transition:border-color .25s,box-shadow .25s}
.guest-card:hover,.guest-card:focus-within{border-color:#6d9f87;box-shadow:0 12px 35px #16302212}
.guest-link{display:grid;grid-template-columns:minmax(0,1.2fr) minmax(0,1fr);color:inherit;text-decoration:none}
.guest-visual{position:relative;aspect-ratio:1104/572;align-self:center;overflow:hidden;background:#0b0f11}
.guest-visual img,.guest-visual iframe{display:block;width:100%;height:100%;object-fit:cover;border:0}
.guest-visual iframe{position:absolute;inset:0;pointer-events:none;opacity:0;transition:opacity .35s}
.guest-visual.ready iframe{opacity:1}
.guest-body{display:flex;flex-direction:column;justify-content:center;gap:18px;padding:32px;min-width:0}
.guest-kicker{font:10px var(--font-mono);letter-spacing:.15em;color:var(--text-muted)}
.guest-body h2{display:flex;justify-content:space-between;gap:16px;font-size:22px;font-weight:500;letter-spacing:-.03em}
.guest-body h2>span{color:var(--text-muted);font-weight:300}
.guest-body p{font-size:13px;line-height:1.95;color:var(--text-secondary)}
.guest-open{display:flex;align-items:center;gap:14px;border-top:1px solid var(--border-color);padding-top:18px;font-size:12px;color:var(--primary-color)}
.guest-open small{margin-left:auto;font-size:10px;color:var(--text-muted)}
.guest-preview-toggle{position:absolute;top:14px;left:14px;display:flex;align-items:center;gap:8px;min-height:36px;padding:7px 12px;border:1px solid #ffffff40;border-radius:30px;background:#101b19d9;color:#fff;font:11px var(--font-mono);cursor:pointer;backdrop-filter:blur(8px)}
.guest-preview-toggle[aria-pressed=true]{background:#e8f3eadb;color:#203c2c;border-color:#203c2c30}
.guest-status{position:absolute;bottom:12px;left:14px;max-width:calc(54% - 28px);font-size:11px;background:var(--bg-card);border-radius:6px;color:var(--text-primary)}
.guest-status:not(:empty){padding:8px}
a:focus-visible,button:focus-visible{outline:3px solid var(--primary-color);outline-offset:-4px}
@media(max-width:760px){.guest-link{grid-template-columns:1fr}.guest-body{padding:24px;gap:14px}.guest-body h2{font-size:21px}.guest-status{top:54px;bottom:auto;max-width:calc(100% - 28px)}}
@media(prefers-reduced-motion:reduce){.guest-card,.guest-visual iframe{transition:none}}
</style>
