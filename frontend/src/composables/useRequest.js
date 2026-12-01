import { onBeforeUnmount, ref } from 'vue'
import { errorText } from '../stores/toast'

/** 保留已有数据，丢弃过期响应，页面不可见时停止轮询。 */
export function useRequest(fetcher, { immediate = true, interval = 0, silentRefresh = true } = {}) {
  const data = ref(null), loading = ref(false), refreshing = ref(false), error = ref(''), updatedAt = ref(null)
  let timer = null, seq = 0, pending = 0, disposed = false, intervalMs = Math.max(0, Number(interval) || 0)
  function stopTimer() { if(timer) clearTimeout(timer); timer = null }
  function schedule() {
    stopTimer()
    if(!intervalMs || disposed) return
    timer = setTimeout(() => {
      if(document.hidden || pending) { schedule(); return }
      run({ silent:silentRefresh }).catch(() => {})
    },intervalMs)
  }
  async function run({ silent = false } = {}) {
    if(disposed) return
    stopTimer()
    const current = ++seq
    pending++
    refreshing.value = true
    loading.value = !silent && data.value === null
    try {
      const value = await fetcher()
      if(current === seq && !disposed) { data.value = value; error.value = ''; updatedAt.value = new Date() }
      return value
    } catch(e) { if(current === seq && !disposed) error.value = errorText(e,'加载失败，请重试'); throw e }
    finally { pending--; if(current === seq && !disposed) { loading.value = false; refreshing.value = false }; if(!pending) schedule() }
  }
  function setAutoInterval(ms) { intervalMs = Math.max(0,Number(ms) || 0); schedule() }
  function setAuto(on) { if(on) schedule(); else stopTimer() }
  if(immediate) run().catch(() => {})
  else schedule()
  onBeforeUnmount(() => { disposed = true; seq++; stopTimer() })
  return { data, loading, refreshing, error, updatedAt, run, setAuto, setAutoInterval, stopTimer }
}
