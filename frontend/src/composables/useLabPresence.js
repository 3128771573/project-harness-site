import { computed, onBeforeUnmount, onMounted, ref, unref, watch } from 'vue'

/**
 * 实验页面的“在场”状态：页面可见、舞台在视口内、减少动态效果偏好。
 * 只做状态采集，不启动任何动画循环。
 * @param {import('vue').Ref<HTMLElement|null>} stage 舞台容器
 */
export function useLabPresence(stage) {
  const hidden = ref(typeof document !== 'undefined' ? document.hidden : false)
  const offscreen = ref(false)
  const prefersReduced = ref(false)
  const allowMotion = ref(false)
  const reduced = computed(() => prefersReduced.value && !allowMotion.value)

  let observer = null
  let media = null
  const observeStage = () => {
    observer?.disconnect()
    observer = null
    const el = unref(stage)
    if (!el || typeof IntersectionObserver === 'undefined') return
    observer = new IntersectionObserver(entries => {
      offscreen.value = !entries.some(entry => entry.isIntersecting)
    }, { threshold: 0 })
    observer.observe(el)
  }
  // 父视图在 mounted 才拿到 LabShell 暴露的节点，不能只在本 composable mounted 时读一次 null。
  watch(stage, observeStage, { flush: 'post' })

  const onVisibility = () => {
    hidden.value = document.hidden
  }
  const onMediaChange = (event) => {
    prefersReduced.value = event.matches
  }

  onMounted(() => {
    if (typeof document !== 'undefined') {
      hidden.value = document.hidden
      document.addEventListener('visibilitychange', onVisibility)
    }
    if (typeof window !== 'undefined' && window.matchMedia) {
      media = window.matchMedia('(prefers-reduced-motion: reduce)')
      prefersReduced.value = media.matches
      if (media.addEventListener) media.addEventListener('change', onMediaChange)
      else if (media.addListener) media.addListener(onMediaChange)
    }
    observeStage()
  })

  onBeforeUnmount(() => {
    if (typeof document !== 'undefined') document.removeEventListener('visibilitychange', onVisibility)
    if (media) {
      if (media.removeEventListener) media.removeEventListener('change', onMediaChange)
      else if (media.removeListener) media.removeListener(onMediaChange)
    }
    if (observer) observer.disconnect()
    observer = null
    media = null
  })

  return { hidden, offscreen, prefersReduced, allowMotion, reduced }
}
