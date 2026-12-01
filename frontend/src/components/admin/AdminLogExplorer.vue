<template>
  <div class="log-explorer">
    <header class="log-head">
      <div><h1>{{ title }}</h1><p>{{ subtitle }}</p></div>
      <div class="log-buttons">
        <router-link v-if="mode === 'visits'" class="btn" to="/admin/analytics">流量概览 ↗</router-link>
        <button class="btn" :disabled="busy" @click="load(true)">{{ busy ? '读取中…' : '刷新记录' }}</button>
        <button class="btn primary" :disabled="busy || !!error || !filtered.length" @click="download('csv')">导出 CSV</button>
        <button class="btn" :disabled="busy || !!error || !filtered.length" @click="download('json')">JSON</button>
      </div>
    </header>
    <nav class="log-tabs" aria-label="日志分类">
      <router-link to="/admin/visits">访问记录</router-link><router-link to="/admin/audit">操作审计</router-link><router-link to="/admin/security">登录记录</router-link>
    </nav>
    <section class="log-overview" aria-label="已加载记录概览">
      <div><span>匹配记录</span><strong>{{ filtered.length.toLocaleString() }}</strong></div>
      <div><span>已加载 / {{ appliedServerQuery ? '服务端匹配总数' : '保留期内总数' }}</span><strong>{{ rows.length.toLocaleString() }} <small>/ {{ total.toLocaleString() }}</small></strong></div>
      <div><span>{{ mode === 'visits' ? '已加载的异常响应' : '已加载的失败记录' }}</span><strong :class="{ danger: failed > 0 }">{{ failed.toLocaleString() }}</strong></div>
    </section>
    <section class="log-panel">
      <div v-if="mode === 'visits' && canReadSubdomains" class="log-filters"><label><span>站点范围</span><select v-model="visitSource" aria-label="站点范围" :disabled="busy" @change="changeVisitSource"><option value="main">主站</option><option value="subdomains">全部子域名</option><option value="test.platformharness.ltd">测试子站 · test</option><option value="s.platformharness.ltd">短链服务 · s</option><option value="status.platformharness.ltd">运行状态 · status</option></select></label></div>
      <p v-if="isSubdomain" class="log-scope" role="status">{{ collectorText }} 子站记录为服务器 HTTP 请求（含资源、跳转和检查），不等于访客人数；不采集查询参数、链接片段或请求正文。历史从接入后开始，Cloudflare 在源站之前拦截的请求不包含在内。</p>
      <form v-if="mode === 'visits'" class="log-server-search" @submit.prevent="searchServer">
        <label><span>检索全部访问记录</span><input v-model.trim="serverQuery" type="search" aria-label="在全部访问记录中搜索 IP 或路径" placeholder="输入 IP 或路径，查询保留期内全部记录" maxlength="64" /></label>
        <button class="btn" :disabled="busy">查询全部</button><button v-if="appliedServerQuery" class="btn" type="button" :disabled="busy" @click="serverQuery = ''; searchServer()">清除查询</button>
      </form>
      <form class="log-filters" role="search" @submit.prevent="page = 1">
        <label class="log-search"><span>关键词</span><input v-model.trim="query" type="search" placeholder="搜索 IP、账号、路径、操作或详情" maxlength="200" /></label>
        <label><span>时间范围</span><select v-model="range"><option value="all">全部已加载</option><option value="today">今天</option><option value="7">近 7 天</option><option value="30">近 30 天</option><option value="custom">自选日期</option></select></label>
        <label><span>{{ mode === 'visits' ? '响应结果' : '操作结果' }}</span><select v-model="result"><option value="all">全部结果</option><option value="ok">{{ mode === 'visits' ? '正常（小于400）' : '成功' }}</option><option value="failed">{{ mode === 'visits' ? '异常（400及以上）' : '失败' }}</option></select></label>
        <label v-if="mode === 'visits'"><span>访问类型</span><select v-model="kind" aria-label="访问类型"><option value="all">{{ isSubdomain?'全部 HTTP 请求':'页面与 API' }}</option><option value="page">仅页面</option><option value="api">仅 API</option><template v-if="isSubdomain"><option value="redirect">仅跳转</option><option value="resource">仅静态资源</option><option value="other">其他请求</option></template></select></label>
        <label v-if="range === 'custom'"><span>开始日期（北京时间）</span><input v-model="start" type="date" /></label>
        <label v-if="range === 'custom'"><span>结束日期（北京时间）</span><input v-model="end" type="date" :min="start" /></label>
        <button type="button" class="btn" @click="reset">重置筛选</button>
      </form>
      <div class="log-scope" role="status"><span>筛选与导出仅包含已加载的记录{{ appliedServerQuery ? `（服务端查询：${appliedServerQuery}）` : '' }}；{{ updatedAt ? `更新于 ${fmtTimeShort(updatedAt)}` : '正在读取' }}，按需刷新。</span><button v-if="hasMore" class="btn" :disabled="busy" @click="load(false)">{{ busy ? '读取中…' : '继续加载 500 条历史记录' }}</button></div>
      <div v-if="error" class="log-alert" role="alert">{{ error }} <button class="btn" :disabled="busy" @click="load(retryReset)">重试</button></div>
      <p v-if="range === 'custom' && start && end && start > end" class="log-alert" role="alert">开始日期不能晚于结束日期。</p>
      <div class="log-scroll">
        <table class="log-table">
          <thead><tr><th>时间 · 北京时间</th><th>{{ mode === 'visits' ? '访问内容' : mode === 'audit' ? '操作内容' : '登录账号' }}</th><th>来源 / 操作人</th><th>结果</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-if="!shown.length"><td colspan="5" class="log-empty">{{ busy ? '正在加载记录…' : error ? '记录读取失败，请重试。' : rows.length ? '已加载范围内没有匹配项，可调整筛选或加载更多历史。' : '暂无记录' }}</td></tr>
            <tr v-for="row in shown" :key="row.id">
              <td class="log-time">{{ fmtDateTime(row.created_time).slice(0, 10) }}<small>{{ fmtDateTime(row.created_time).slice(11) }}</small></td>
              <td class="log-content"><strong>{{ mode === 'audit' ? actionLabel(row.action) : mode === 'login' ? row.email || row.uid || '未记录账号' : row.host ? row.host + ' · ' + row.method : row.method === 'PAGE' ? '页面浏览' : row.method || 'API 请求' }}</strong><p :title="recordSummary(row, mode)">{{ recordSummary(row, mode) }}</p></td>
              <td class="log-source"><button v-if="row.ip" class="log-ip" :title="`筛选 IP ${row.ip}`" @click="query = row.ip">{{ row.ip }}</button><span v-else>未记录 IP</span><small>{{ mode === 'audit' ? row.actor_name || '系统' : mode === 'visits' ? row.username || (row.uid ? '已登录用户' : '访客') : row.device || '未记录设备' }}</small></td>
              <td><span class="log-badge" :class="rowResult(row)">{{ mode === 'visits' ? row.status_code ?? '未知' : row.success ? '成功' : '失败' }}</span></td>
              <td><button class="btn log-detail-button" :aria-label="`查看记录详情 ${row.id}`" @click="openDetail(row)">详情 ↗</button></td>
            </tr>
          </tbody>
        </table>
      </div>
      <div class="log-pager"><label>每页 <select v-model.number="pageSize"><option :value="20">20 条</option><option :value="50">50 条</option><option :value="100">100 条</option></select></label><AdminPager :page="page" :total-pages="pages" :total="filtered.length" :page-size="pageSize" @change="page = $event" /></div>
      <p class="log-export-note">导出当前筛选下的 {{ filtered.length }} 条已加载记录，包含完整字段；文件可能含 IP、账号等信息，请妥善保存。</p>
    </section>
    <dialog ref="dialog" class="log-dialog" aria-labelledby="log-detail-title" @click="closeOnBackdrop" @close="selected = null">
      <template v-if="selected"><header><div><h2 id="log-detail-title">记录详情</h2><p>{{ fmtDateTime(selected.created_time) }} · 北京时间</p></div><button class="btn" aria-label="关闭详情" @click="dialog.close()">关闭 ×</button></header>
        <dl><div v-for="[key,label] in detailFields" :key="key"><dt>{{ label }}</dt><dd><pre v-if="key === 'detail'">{{ pretty(selected[key]) }}</pre><span v-else>{{ selected[key] ?? '—' }}</span></dd></div></dl>
        <details><summary>查看原始记录</summary><pre>{{ JSON.stringify(selected, null, 2) }}</pre></details>
      </template>
    </dialog>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import api from '../../api/client'
import AdminPager from './AdminPager.vue'
import { errorText, toast } from '../../stores/toast'
import { useAccountStore } from '../../stores/account'
import { fmtDate, fmtDateTime, fmtTimeShort } from '../../utils/format'
import { actionLabel, fields, recordSuccess, recordSummary, recordsCsv } from '../../utils/logRecords'

const props = defineProps({ mode: { type:String, required:true } })
const mode = props.mode
const config = { visits:['访问记录','查看页面和 API 请求，点击 IP 快速筛选。','/admin/visits'], audit:['操作审计','按操作人、操作内容和结果查找后台变更。','/admin/audit-logs'], login:['登录记录','查看登录验证结果、来源 IP 和设备。','/admin/login-logs'] }[mode]
const [title, subtitle, endpoint] = config
const account=useAccountStore(),canReadSubdomains=computed(()=>account.user?.role==='super_admin')
const visitSource=ref('main'),collection=ref(null),isSubdomain=computed(()=>mode==='visits'&&visitSource.value!=='main')
const collectorText=computed(()=>{if(!collection.value)return '尚未收到采集状态，请稍后刷新。';const c=collection.value,stale=Date.now()-new Date(c.last_ingested_at).getTime()>180000;return `${stale?'采集可能延迟':'最近同步'}：${fmtDateTime(c.last_ingested_at)}（北京时间）；开始记录于 ${fmtDateTime(c.started_at)}。${c.backlog_bytes>0?'部分请求仍在排队同步。':''}`})
const rows = ref([]), total = ref(0), busy = ref(false), error = ref(''), updatedAt = ref(null)
const query = ref(''), range = ref('all'), result = ref('all'), kind = ref('all'), start = ref(''), end = ref('')
const serverQuery = ref(''), appliedServerQuery = ref('')
const page = ref(1), pageSize = ref(20), selected = ref(null), dialog = ref(null)
let nextPage = 1, disposed = false, controller, retryReset = true
const hasMore = ref(false)
const failed = computed(() => rows.value.filter(row => mode === 'visits' ? row.status_code >= 400 : row.success === false).length)
const filtered = computed(() => {
  const tokens = query.value.toLowerCase().split(/\s+/).filter(Boolean)
  const today = fmtDate(new Date()), days = Number(range.value), now = Date.now()
  return rows.value.filter(row => {
    if (tokens.length && !tokens.every(word => (Object.values(row).join(' ') + ' ' + actionLabel(row.action)).toLowerCase().includes(word))) return false
    if (result.value === 'ok' && !recordSuccess(row, mode)) return false
    if (result.value === 'failed' && !(mode === 'visits' ? row.status_code >= 400 : row.success === false)) return false
    if (mode === 'visits' && kind.value !== 'all' && (isSubdomain.value ? row.kind !== kind.value : (row.method === 'PAGE') !== (kind.value === 'page'))) return false
    const date = fmtDate(row.created_time)
    if (range.value === 'today' && date !== today) return false
    if (days > 0 && !(new Date(row.created_time).getTime() >= now - days * 86400000)) return false
    if (range.value === 'custom' && ((start.value && date < start.value) || (end.value && date > end.value))) return false
    return true
  })
})
const pages = computed(() => Math.max(1, Math.ceil(filtered.value.length / pageSize.value)))
const shown = computed(() => filtered.value.slice((page.value - 1) * pageSize.value, page.value * pageSize.value))
const detailFields = computed(() => fields[mode].filter(([key]) => key !== 'created_time'))
watch([query, range, result, kind, start, end, pageSize], () => { page.value = 1 })
watch(pages, value => { page.value = Math.min(page.value, value) })
function rowResult(row) { return mode === 'visits' && row.status_code == null ? 'unknown' : recordSuccess(row, mode) ? 'ok' : 'failed' }
async function load(reset = true) {
  if (busy.value || disposed) return
  retryReset = reset
  busy.value = true; error.value = ''
  controller = new AbortController()
  // Each batch is bounded and sequential; no full-table download or background polling.
  let requested = reset ? 1 : nextPage
  let collected = reset ? [] : [...rows.value]
  const seen = new Set(collected.map(row => row.id))
  try {
    for (let n = 0; n < 5; n++) {
      const {data} = await api.get(isSubdomain.value?'/admin/subdomain-visits':endpoint, { params:{page:requested,page_size:100,keyword:appliedServerQuery.value || undefined,host:isSubdomain.value&&visitSource.value!=='subdomains'?visitSource.value:undefined}, signal:controller.signal })
      if (disposed) return
      if(isSubdomain.value)collection.value=data.collection||null
      for (const row of data.items) if (!seen.has(row.id)) { collected.push(row); seen.add(row.id) }
      rows.value = [...collected]; total.value = data.total; nextPage = ++requested
      hasMore.value = data.items.length === 100 && (requested - 1) * 100 < data.total
      updatedAt.value = new Date()
      if (!hasMore.value) break
    }
    if (reset) page.value = 1
  } catch (e) {
    if (!disposed) error.value = errorText(e, '读取失败，已显示的记录保留，请重试。')
    // A partial batch can safely continue at the next unread page.
    if (collected.length) retryReset = false
  } finally { if (!disposed) busy.value = false }
}
function reset() { query.value = ''; range.value = 'all'; result.value = 'all'; kind.value = 'all'; start.value = ''; end.value = '' }
function changeVisitSource(){if(busy.value)return;reset();collection.value=null;serverQuery.value='';appliedServerQuery.value='';rows.value=[];total.value=0;hasMore.value=false;nextPage=1;page.value=1;load(true)}
function searchServer() { if (busy.value) return; appliedServerQuery.value = serverQuery.value; rows.value = []; total.value = 0; hasMore.value = false; nextPage = 1; page.value = 1; load(true) }
function openDetail(row) { selected.value = row; dialog.value.showModal() }
function closeOnBackdrop(e) { if (e.target === dialog.value) { const r = dialog.value.getBoundingClientRect(); if(e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) dialog.value.close() } }
function pretty(value) { try { return JSON.stringify(JSON.parse(value), null, 2) } catch { return value || '—' } }
function download(format) {
  if (busy.value || error.value || !filtered.value.length) return
  const metadata = {site:'Harness',category:title,source:mode==='visits'?visitSource.value:mode,generated_at:new Date().toISOString(),time_zone:'Asia/Shanghai',scope:'filtered_loaded_records',loaded:rows.value.length,total:total.value,exported:filtered.value.length,filters:{server_keyword:appliedServerQuery.value,keyword:query.value,range:range.value,result:result.value,kind:kind.value,start:start.value,end:end.value}}
  const content = format === 'csv' ? recordsCsv(filtered.value,mode) : JSON.stringify({metadata,items:filtered.value},null,2)
  const url = URL.createObjectURL(new Blob([content], {type:format === 'csv' ? 'text/csv;charset=utf-8' : 'application/json;charset=utf-8'}))
  const a = document.createElement('a'); a.href = url; a.download = `Harness-${title}-${fmtDateTime(new Date()).replace(/[^0-9]/g,'')}.${format}`
  document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url),1000)
  toast(`已导出 ${filtered.value.length} 条${title}`,'success')
}
load()
onBeforeUnmount(() => { disposed = true; controller?.abort(); dialog.value?.close() })
</script>

<style scoped src="../../assets/admin.css"></style>
<style scoped src="../../assets/admin-logs.css"></style>
