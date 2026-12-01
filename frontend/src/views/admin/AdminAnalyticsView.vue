<template>
  <div class="traffic-page" :aria-busy="refreshing">
    <header class="traffic-head">
      <div><h1>流量概览<span class="private-label"><AppIcon name="lock" />仅管理员可见</span></h1><p>查看已记录的页面浏览、访问来源与设备分布。</p></div>
      <div class="traffic-actions"><div class="period-switch" role="group" aria-label="统计时间范围"><button v-for="value in [7,30,90]" :key="value" :aria-pressed="days === value" @click="days = value">近 {{ value }} 天</button></div><button class="traffic-refresh" :disabled="refreshing" @click="refresh">{{ refreshing ? '更新中…' : '刷新数据' }}<AppIcon name="refresh" /></button></div>
    </header>
    <div class="traffic-meta"><span class="live-dot" /><span v-if="report">{{ report.from_date }} — {{ report.to_date }} · 北京时间</span><span v-else>北京时间 · 第一方页面统计</span><span v-if="updatedAt" class="last-updated">更新于 {{ fmtTimeShort(updatedAt) }}</span></div>
    <div v-if="error" class="traffic-error" role="alert">{{ error }} <button @click="refresh">重新加载</button><span v-if="report">下方保留上次成功加载的数据。</span></div>
    <p v-if="report && !report.page_analysis_enabled" class="traffic-notice">页面统计当前已关闭，以下仅展示保留期内的历史记录。</p>
    <p v-if="report?.retention_days && report.days > report.retention_days" class="traffic-notice">页面记录保留 {{ report.retention_days }} 天。更早的日期可能已清理，图中的零值不代表当时没有访问。</p>

    <template v-if="report">
      <section class="traffic-metrics" aria-label="关键指标">
        <article v-for="metric in metrics" :key="metric.label"><div class="metric-top"><span>{{ metric.label }}</span><AppIcon :name="metric.icon" /></div><strong>{{ number(metric.value) }}</strong><p>{{ metric.note }}</p></article>
      </section>
      <section class="traffic-panel trend-panel">
        <div class="panel-heading"><div><h2>访问趋势</h2></div><div class="chart-legend"><span><i />页面浏览</span><span><i class="secondary" />独立 IP</span></div></div>
        <p v-if="!report.summary.page_views" class="chart-empty">所选时段暂无页面浏览记录。仅统计允许可选分析的访问。</p>
        <figure class="traffic-chart" aria-label="每天的页面浏览与独立 IP 趋势" @pointermove="inspectChart" @pointerleave="selected = null">
          <svg viewBox="0 0 840 246" role="img"><title>近 {{ report.days }} 天访问趋势；精确数值见下方数据表</title><defs><linearGradient id="traffic-area" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="var(--traffic-accent)" stop-opacity=".2"/><stop offset="1" stop-color="var(--traffic-accent)" stop-opacity="0"/></linearGradient></defs>
            <g v-for="tick in ticks" :key="tick.value"><line x1="44" x2="822" :y1="tick.y" :y2="tick.y" class="chart-grid"/><text x="32" :y="tick.y + 4" text-anchor="end" class="chart-label">{{ number(tick.value) }}</text></g>
            <path :d="area" fill="url(#traffic-area)"/><path :d="line('views')" class="chart-line"/><path :d="line('unique_ips')" class="chart-line secondary"/>
            <g v-if="selected !== null"><line :x1="x(selected)" :x2="x(selected)" y1="18" y2="208" class="chart-guide"/><circle :cx="x(selected)" :cy="y(report.trend[selected].views)" r="5" class="chart-point"/></g>
            <text v-for="index in axisLabels" :key="index" :x="x(index)" y="235" :text-anchor="index === 0 ? 'start' : index === report.trend.length - 1 ? 'end' : 'middle'" class="chart-label">{{ report.trend[index].date.slice(5).replace('-', '/') }}</text>
          </svg>
          <figcaption v-if="selected !== null" class="chart-reading">{{ report.trend[selected].date }} <b>{{ number(report.trend[selected].views) }}</b> 次浏览 · <b>{{ number(report.trend[selected].unique_ips) }}</b> 个 IP</figcaption>
          <figcaption v-else class="chart-reading">每日页面浏览，不包含 API 请求；今天的数据仍在累积。</figcaption>
        </figure>
        <details class="traffic-data-table"><summary>查看每日数据</summary><div class="traffic-table-scroll"><table><thead><tr><th>日期（北京）</th><th>页面浏览</th><th>独立 IP</th></tr></thead><tbody><tr v-for="point in report.trend" :key="point.date"><td>{{ point.date }}</td><td>{{ number(point.views) }}</td><td>{{ number(point.unique_ips) }}</td></tr></tbody></table></div></details>
      </section>

      <div class="traffic-columns">
        <section class="traffic-panel"><div class="panel-heading"><div><h2>访问来源</h2></div><span class="panel-total">{{ number(report.summary.external_views) }} 次外部来源</span></div>
          <div class="source-tabs" role="group" aria-label="来源展示方式"><button :aria-pressed="sourceMode === 'sites'" @click="sourceMode = 'sites'">来源站点</button><button :aria-pressed="sourceMode === 'channels'" @click="sourceMode = 'channels'">渠道分类</button></div>
          <div v-if="sourceRows.length" class="traffic-bars"><div v-for="(item,index) in sourceRows" :key="item.label" class="bar-item"><div class="bar-label"><span><i :class="['source-dot', `source-${item.channel || item.key}`]"/>{{ item.label }}</span><b>{{ number(item.views) }}<small>{{ percent(item.views) }}%</small></b></div><div class="bar-track"><div :style="{width: `${percent(item.views)}%`, opacity: 1 - Math.min(index,7) * .065}" /></div></div></div><p v-else class="traffic-empty">所选时段暂无来源记录。</p>
          <p class="panel-footnote">按每次页面浏览的来源归类。未携带来源的访问显示为“直接或未知”，不等于全部为直接输入网址。</p>
        </section>
        <section class="traffic-panel"><div class="panel-heading"><div><h2>页面排行</h2></div><span class="panel-total">热门页面</span></div>
          <div v-if="report.pages.length" class="popular-pages"><div v-for="(item,index) in report.pages" :key="item.path" class="popular-row"><span class="page-rank">{{ String(index + 1).padStart(2,'0') }}</span><div><b>{{ pageName(item.path) }}</b><code :title="item.path">{{ item.path }}</code></div><span class="page-views">{{ number(item.views) }}<small>次浏览</small></span></div></div><p v-else class="traffic-empty">暂时没有页面浏览记录。</p>
        </section>
      </div>
      <div class="traffic-columns lower-columns">
        <section class="traffic-panel"><div class="panel-heading"><div><h2>设备分布</h2></div></div><div class="device-overview"><div class="device-ring" :style="{background: deviceGradient}" role="img" :aria-label="deviceDescription"><div><strong>{{ number(report.summary.unique_ips) }}</strong><span>独立 IP</span></div></div><div class="device-legend"><div v-for="(item,index) in report.devices" :key="item.label"><i :style="{background: colors[index % colors.length]}"/><span>{{ item.label }}</span><b>{{ percent(item.views) }}%</b></div><p v-if="!report.devices.length" class="traffic-empty">暂无设备数据</p></div></div></section>
        <section class="traffic-panel"><div class="panel-heading"><div><h2>浏览器分布</h2></div></div><div v-if="report.browsers.length" class="browser-list"><div v-for="item in report.browsers" :key="item.label"><span class="browser-mark">{{ item.label.slice(0,1) }}</span><span>{{ item.label }}</span><b>{{ number(item.views) }}<small>{{ percent(item.views) }}%</small></b></div></div><p v-else class="traffic-empty">暂无浏览器数据</p></section>
      </div>
      <aside class="traffic-method"><AppIcon name="shield"/><div><h2>统计口径与范围</h2><p>仅统计本站已记录的页面浏览。自 2026-10-21 版本起，新记录仅覆盖主动允许可选分析的浏览器；拒绝、未选择和静态独立展示页不会计入页面分析，不能代表全部流量。独立 IP 不等于独立人数；共用网络、代理、自动化访问都会影响统计。来源可能被浏览器隐藏，设备由 User-Agent 粗略识别。当前未接入 IP 地区库，不推测省市；不新增第三方追踪、Cookie 或指纹。</p><router-link to="/admin/visits">查看访问明细 <span>↗</span></router-link></div></aside>
    </template>
    <div v-else-if="loading" class="traffic-loading" role="status"><div/><div/><div/><p>正在整理访问数据…</p></div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import api from '../../api/client'
import AppIcon from '../../components/AppIcon.vue'
import { useRequest } from '../../composables/useRequest'
import { fmtTimeShort } from '../../utils/format'
const days = ref(7), selected = ref(null), sourceMode = ref('sites')
const { data: report, loading, refreshing, error, updatedAt, run } = useRequest(async () => (await api.get('/admin/analytics', {params:{days:days.value}})).data)
const refresh = () => run().catch(() => {})
watch(days, () => { selected.value = null; refresh() })
const number = value => new Intl.NumberFormat('zh-CN').format(value || 0)
const percent = value => report.value?.summary.page_views ? Math.round(value / report.value.summary.page_views * 1000) / 10 : 0
const metrics = computed(() => { const s = report.value.summary; return [
  {label:'页面浏览',value:s.page_views,note:'统计范围内的页面打开次数',icon:'activity'},
  {label:'独立 IP',value:s.unique_ips,note:'按网络地址去重，不代表人数',icon:'globe'},
  {label:'今日浏览',value:s.today_views,note:'北京时间 00:00 至现在',icon:'clock'},
  {label:'被访问页面',value:s.active_pages,note:'统计范围内的不同页面路径',icon:'layers'},
] })
const maximum = computed(() => Math.max(4, Math.ceil(Math.max(...(report.value?.trend.map(p=>p.views)||[0])) / 4) * 4))
const x = i => report.value.trend.length === 1 ? 433 : 44 + i / (report.value.trend.length - 1) * 778
const y = value => 208 - value / maximum.value * 190
const ticks = computed(() => Array.from({length:5},(_,i)=>({value:maximum.value*i/4,y:y(maximum.value*i/4)})))
const axisLabels = computed(() => [...new Set([0,Math.floor((report.value.trend.length-1)/2),report.value.trend.length-1])])
const line = key => report.value.trend.map((p,i)=>`${i?'L':'M'}${x(i).toFixed(2)},${y(p[key]).toFixed(2)}`).join(' ')
const area = computed(() => `${line('views')} L${x(report.value.trend.length-1)},208 L${x(0)},208 Z`)
function inspectChart(event) { const box=event.currentTarget.querySelector('svg').getBoundingClientRect(); selected.value=Math.max(0,Math.min(report.value.trend.length-1,Math.round(((event.clientX-box.left)/box.width*840-44)/778*(report.value.trend.length-1)))) }
const sourceRows = computed(() => sourceMode.value === 'sites' ? report.value.sources : report.value.channels)
const colors=['#289b83','#70b8a8','#647e9c','#c8b37a','#8f86ac','#b9c6c1']
const deviceGradient = computed(() => { let start=0; const stops=report.value.devices.map((p,i)=>{const end=start+ p.views/(report.value.summary.page_views||1)*100; const stop=`${colors[i%colors.length]} ${start}% ${end}%`;start=end;return stop}); return stops.length ? `conic-gradient(${stops.join(',')})` : 'var(--border-color)' })
const deviceDescription = computed(() => report.value.devices.map(p=>`${p.label} ${percent(p.views)}%`).join('，') || '暂无设备数据')
const names={'/':'网站首页','/demo':'交互实验室','/projects':'作品集','/docs':'网站说明','/privacy':'隐私说明','/login':'登录','/dashboard':'个人空间','/settings':'账号设置','/demo/gravity':'引力沙盒','/demo/ink':'流光画布','/demo/kaleidoscope':'镜面万花筒','/demo/sound':'声音花园','/demo/clock':'奇怪时钟','/demo/wheel':'选择转盘'}
const pageName = path => names[path] || (path.startsWith('/projects/') ? '作品详情' : '其他页面')
</script>
<style scoped src="../../assets/analytics.css"></style>
