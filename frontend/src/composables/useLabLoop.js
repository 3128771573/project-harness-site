import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useLabPresence } from './useLabPresence'

/** 运行意图与临时暂停分开；stop() 从回调内调用也会真正结束循环。 */
export function useLabLoop({ stage, onFrame, fps = 60, autoStart = true, respectReduced = true }) {
  const presence = useLabPresence(stage)
  const enabled = ref(autoStart), manual = ref(false), overlay = ref(false), running = ref(false)
  const perf = ref({ fps: 0, p50: 0, p95: 0, frames: 0 })
  const reducedBlocked = computed(() => respectReduced && presence.reduced.value)
  const shouldRun = computed(() => enabled.value && !manual.value && !presence.hidden.value &&
    !presence.offscreen.value && !overlay.value && !reducedBlocked.value)
  let raf = 0, lastTs = null, lastDraw = null, pending = 0, lastPublish = 0, mounted = false, disposed = false
  let samples = []
  const cancel = () => {
    if (raf) cancelAnimationFrame(raf)
    raf = 0; running.value = false; lastTs = null; lastDraw = null; pending = 0
  }
  const schedule = () => {
    if (mounted && !disposed && shouldRun.value && !raf) raf = requestAnimationFrame(tick)
  }
  const tick = ts => {
    raf = 0
    if (!shouldRun.value || disposed) { cancel(); return }
    running.value = true
    if (lastTs === null) lastTs = ts
    pending = Math.min(.05, pending + Math.max(0, (ts - lastTs) / 1000)); lastTs = ts
    if (lastDraw === null || ts - lastDraw >= 1000 / Math.max(1, fps) - .3) {
      if (lastDraw !== null) samples.push(ts - lastDraw)
      if (samples.length > 120) samples.shift()
      lastDraw = ts
      if (samples.length >= 10 && ts - lastPublish >= 500) {
        const sorted = [...samples].sort((a,b)=>a-b)
        perf.value = { fps: Math.round(1000 / (samples.reduce((a,b)=>a+b,0) / samples.length)),
          p50: +sorted[Math.floor(sorted.length*.5)].toFixed(2), p95: +sorted[Math.min(sorted.length-1,Math.floor(sorted.length*.95))].toFixed(2), frames: samples.length }
        lastPublish = ts
      }
      const dt = pending; pending = 0
      try { onFrame(dt, ts) } catch (error) { enabled.value = false; cancel(); console.error('[lab] frame failed', error) }
    }
    schedule()
  }
  const start = () => { if (!disposed) { enabled.value = true; schedule() } }
  const stop = () => { enabled.value = false; cancel() }
  const setPaused = value => { manual.value = Boolean(value) }
  const togglePause = () => { setPaused(!manual.value); if (!manual.value) start() }
  const setOverlay = value => { overlay.value = Boolean(value) }
  const requestDraw = () => {
    if (disposed) return
    try { onFrame(0, performance.now()) } catch (error) { console.error('[lab] draw failed', error) }
  }
  watch(shouldRun, value => { if (value) schedule(); else cancel() }, { flush: 'sync' })
  onMounted(() => { mounted = true; schedule() })
  onBeforeUnmount(() => { disposed = true; stop(); samples = [] })
  const statusText = computed(() => {
    if (manual.value) return '已暂停'
    if (reducedBlocked.value) return '减少动态效果：已暂停'
    if (presence.hidden.value) return '页面隐藏：已暂停'
    if (presence.offscreen.value) return '舞台离屏：已暂停'
    if (overlay.value) return '弹层打开：已暂停'
    return enabled.value ? '运行中' : '就绪'
  })
  return { ...presence, manual, running, perf, reducedBlocked, statusText, start, stop,
    requestDraw, setPaused, togglePause, setOverlay }
}
