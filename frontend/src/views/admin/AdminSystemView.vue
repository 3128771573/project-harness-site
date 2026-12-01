<template>
  <div>
    <header class="page-head">
      <div>
        <h1>系统监控</h1>
        <p class="sub">
          {{ sys?.system?.hostname || '服务器' }} · {{ sys?.system?.os || '' }}
          <span class="live-badge"><span v-if="intervalMs" class="pulse-dot"></span>{{ intervalMs ? '自动刷新' : '已暂停' }}</span>
        </p>
      </div>
      <div class="toolbar">
        <div class="seg" role="group" aria-label="刷新频率">
          <button
            v-for="opt in INTERVALS"
            :key="opt.ms"
            type="button"
            :class="{ active: intervalMs === opt.ms }"
            :aria-pressed="intervalMs === opt.ms"
            @click="pickInterval(opt.ms)"
          >{{ opt.label }}</button>
        </div>
        <button class="btn" :disabled="refreshing" @click="refresh">
          <svg viewBox="0 0 24 24" style="width:14px;height:14px;fill:currentColor"><path d="M17.65 6.35A7.95 7.95 0 0012 4a8 8 0 108 8h-2a6 6 0 11-1.76-4.24L13 11h7V4l-2.35 2.35z"/></svg>
          {{ refreshing ? '刷新中…' : '立即刷新' }}
        </button>
        <span v-if="updatedAt" class="sample-time">
          更新于 <b>{{ clock }}</b><span v-if="sampleMs"> · 采样 {{ sampleMs }}ms</span>
        </span>
      </div>
    </header>

    <div v-if="error" class="panel">
      <p class="error-text">
        {{ error }}
        <button class="btn" type="button" style="margin-left:10px" @click="refresh">重试</button>
      </p>
    </div>

    <template v-else-if="sys">
      <!-- 运行概览：三个环形仪表 + 趋势 -->
      <section class="monitor-hero">
        <div class="hero-head">
          <div class="hero-title">运行概览 <span class="live-tag">LIVE</span></div>
          <div class="hero-meta">
            已运行 {{ sys.system.uptime }} · {{ sys.system.processes }} 个进程 · {{ sys.system.arch }}
          </div>
        </div>

        <div class="gauges">
          <div class="gauge-tile">
            <GaugeRing :value="sys.cpu.percent" label="CPU" :hint="`${sys.cpu.cores} 核`" tone="accent" />
            <div class="facts">
              <div class="fact"><span>频率</span><b>{{ sys.cpu.freq }}</b></div>
              <div class="fact"><span>负载 1m</span><b>{{ sys.cpu.load[0] }}</b></div>
              <div class="fact"><span>负载 5m</span><b>{{ sys.cpu.load[1] }}</b></div>
            </div>
          </div>

          <div class="gauge-tile">
            <GaugeRing :value="sys.memory.percent" label="内存" :hint="`${sys.memory.total_gb} GB`" />
            <div class="facts">
              <div class="fact"><span>已用</span><b>{{ sys.memory.used_gb }} GB</b></div>
              <div class="fact"><span>可用</span><b>{{ sys.memory.available_gb }} GB</b></div>
              <div class="fact"><span>Swap</span><b>{{ sys.memory.swap_used_gb }} GB</b></div>
            </div>
          </div>

          <div class="gauge-tile">
            <GaugeRing :value="sys.disk.main.percent" label="磁盘" :hint="sys.disk.main.mount" tone="auto" />
            <div class="facts">
              <div class="fact"><span>已用</span><b>{{ sys.disk.main.used_gb }} GB</b></div>
              <div class="fact"><span>可用</span><b>{{ sys.disk.main.free_gb }} GB</b></div>
              <div class="fact"><span>分区</span><b>{{ sys.disk.mounts.length }} 个</b></div>
            </div>
          </div>
        </div>

        <div class="trend-box">
          <div class="trend-cell">
            <div class="trend-label"><span>CPU 使用率 · {{ windowLabel }}</span><b>{{ sys.cpu.percent }}%</b></div>
            <SparkLine :values="cpuHistory" :max="100" :height="44" color="#818cf8" />
          </div>
          <div class="trend-cell">
            <div class="trend-label"><span>内存使用率</span><b>{{ sys.memory.percent }}%</b></div>
            <SparkLine :values="memHistory" :max="100" :height="44" color="#34d399" />
          </div>
        </div>
      </section>

      <!-- 内存构成 + CPU 负载 -->
      <div class="detail-grid">
        <section class="detail-card">
          <div class="detail-head">
            <span class="detail-title"><span class="ico">◫</span>内存构成</span>
            <span class="detail-sub">{{ sys.memory.used_gb }} / {{ sys.memory.total_gb }} GB</span>
          </div>
          <div class="seg-bar">
            <i :style="{ width: memSeg.used + '%', background: 'linear-gradient(90deg,#818cf8,#6366f1)' }"></i>
            <i :style="{ width: memSeg.cache + '%', background: 'linear-gradient(90deg,#22d3ee,#0891b2)' }"></i>
            <i :style="{ width: memSeg.free + '%', background: 'var(--admin-border)' }"></i>
          </div>
          <div class="legend">
            <span><i style="background: #6366f1"></i>已用 {{ sys.memory.used_gb }} GB</span>
            <span><i style="background: #0891b2"></i>缓存/缓冲 {{ sys.memory.buff_cache_gb }} GB</span>
            <span><i style="background: #64748b"></i>空闲 {{ sys.memory.free_gb }} GB</span>
            <span><i style="background: #a78bfa"></i>Swap {{ sys.memory.swap_used_gb }} / {{ sys.memory.swap_total_gb }} GB</span>
          </div>
        </section>

        <section class="detail-card">
          <div class="detail-head">
            <span class="detail-title"><span class="ico">⚡</span>负载均值</span>
            <span class="detail-sub">{{ sys.cpu.cores }} 核 · {{ sys.cpu.freq }}</span>
          </div>
          <div class="loadbars">
            <div v-for="(l, i) in sys.cpu.load" :key="i" class="loadrow">
              <span>{{ ['1 分钟', '5 分钟', '15 分钟'][i] }}</span>
              <div class="track"><div class="fill" :style="{ width: loadPct(l) + '%' }"></div></div>
              <b>{{ l.toFixed(2) }}</b>
            </div>
          </div>
          <div class="legend" style="margin-top: 12px">
            <span>型号 {{ shortModel }}</span>
          </div>
        </section>
      </div>

      <!-- 网络 -->
      <section class="panel">
        <div class="panel-title">网络实时流量 <span class="live-tag">LIVE</span></div>
        <p class="panel-sub">非回环网卡累计速率 · 每次采样与上次对比</p>
        <div class="net-cards">
          <div class="net-tile down">
            <div class="arrow">↓</div>
            <div>
              <div class="k">下载速率</div>
              <div class="v">{{ fmtSpeed(sys.network.rx_kbs) }}</div>
            </div>
          </div>
          <div class="net-tile up">
            <div class="arrow">↑</div>
            <div>
              <div class="k">上传速率</div>
              <div class="v">{{ fmtSpeed(sys.network.tx_kbs) }}</div>
            </div>
          </div>
          <div class="net-tile total">
            <div class="arrow">⇅</div>
            <div>
              <div class="k">累计流量（含本月）</div>
              <div class="v small">↓ {{ sys.network.rx_total_gb }} GB · ↑ {{ sys.network.tx_total_gb }} GB</div>
            </div>
          </div>
        </div>
        <div class="trend-box" style="border-top: none; padding-top: 0; margin-top: 0">
          <div class="trend-cell">
            <div class="trend-label"><span>下载趋势</span><b>{{ peakLabel(rxHistory) }}</b></div>
            <SparkLine :values="rxHistory" :height="46" color="#38bdf8" />
          </div>
          <div class="trend-cell">
            <div class="trend-label"><span>上传趋势</span><b>{{ peakLabel(txHistory) }}</b></div>
            <SparkLine :values="txHistory" :height="46" color="#34d399" />
          </div>
        </div>
      </section>

      <!-- 系统信息 -->
      <section class="panel">
        <div class="panel-title">主机信息</div>
        <div class="info-grid">
          <div class="info-tile">
            <div><div class="k">主机名</div><div class="v mono">{{ sys.system.hostname }}</div></div>
          </div>
          <div class="info-tile">
            <div><div class="k">操作系统</div><div class="v">{{ sys.system.os }}</div></div>
          </div>
          <div class="info-tile">
            <div><div class="k">内核</div><div class="v mono">{{ sys.system.kernel }}</div></div>
          </div>
          <div class="info-tile">
            <div><div class="k">架构</div><div class="v mono">{{ sys.system.arch }}</div></div>
          </div>
          <div class="info-tile">
            <div><div class="k">运行时长</div><div class="v">{{ sys.system.uptime }}</div></div>
          </div>
          <div class="info-tile">
            <div><div class="k">进程数</div><div class="v">{{ sys.system.processes }}</div></div>
          </div>
          <div class="info-tile" style="grid-column: span 2">
            <div><div class="k">IP 地址</div><div class="v mono">{{ (sys.system.ip || []).join('  ') || '—' }}</div></div>
          </div>
        </div>
      </section>

      <!-- 分区明细 -->
      <section class="panel">
        <div class="panel-title">磁盘分区</div>
        <div class="table-wrap" style="border: none; border-radius: 0; box-shadow: none">
          <table class="table">
            <thead>
              <tr>
                <th>设备</th>
                <th>挂载点</th>
                <th>容量</th>
                <th>已用</th>
                <th>可用</th>
                <th style="width: 200px">使用率</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="m in sys.disk.mounts" :key="m.mount">
                <td class="uid-cell">{{ m.device }}</td>
                <td class="muted">{{ m.mount }}</td>
                <td>{{ m.total_gb }} GB</td>
                <td>{{ m.used_gb }} GB</td>
                <td>{{ m.free_gb }} GB</td>
                <td>
                  <div style="display: flex; align-items: center; gap: 10px">
                    <div class="loadrow" style="flex: 1; grid-template-columns: 1fr">
                      <div class="track"><div class="fill" :style="{ width: m.percent + '%', background: pctColor(m.percent) }"></div></div>
                    </div>
                    <b style="font-size: 12px; font-variant-numeric: tabular-nums">{{ m.percent }}%</b>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <!-- 温度 -->
      <section v-if="sys.temps.length" class="panel">
        <div class="panel-title">温度传感器</div>
        <div class="chip-row">
          <span v-for="t in sys.temps" :key="t.name" class="chip">
            {{ t.name }}
            <b :style="{ color: tempColor(t.temp) }">{{ t.temp }}°C</b>
          </span>
        </div>
      </section>
    </template>

    <section v-else class="panel"><p class="muted">加载中…</p></section>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import api from '../../api/client'
import { useRequest } from '../../composables/useRequest'
import { fmtTimeShort } from '../../utils/format'
import GaugeRing from '../../components/admin/GaugeRing.vue'
import SparkLine from '../../components/admin/SparkLine.vue'

const INTERVALS = [
  { ms: 2000, label: '2s' },
  { ms: 5000, label: '5s' },
  { ms: 10000, label: '10s' },
  { ms: 30000, label: '30s' },
  { ms: 0, label: '暂停' },
]

const STORAGE_KEY = 'harness-admin-refresh'
const savedInterval = localStorage.getItem(STORAGE_KEY)
const stored = savedInterval === null ? NaN : Number(savedInterval)
const intervalMs = ref(INTERVALS.some(option => option.ms === stored) ? stored : 5000)

const sampleMs = ref(0)
const HISTORY = 48
const cpuHistory = ref([])
const memHistory = ref([])
const rxHistory = ref([])
const txHistory = ref([])

const { data, refreshing, error, updatedAt, run, setAutoInterval } = useRequest(
  async () => {
    const started = performance.now()
    const { data: payload } = await api.get('/admin/system/status')
    sampleMs.value = Math.round(performance.now() - started)
    return payload
  },
  { interval: intervalMs.value || 0 },
)

const sys = computed(() => data.value)
const clock = computed(() => (updatedAt.value ? fmtTimeShort(updatedAt.value) : ''))
const windowLabel = computed(() => {
  if (!intervalMs.value) return '最近 4 分钟'
  const seconds = Math.round((HISTORY * intervalMs.value) / 1000)
  return seconds >= 60 ? `最近 ${Math.round(seconds / 60)} 分钟` : `最近 ${seconds} 秒`
})
const shortModel = computed(() => {
  const model = sys.value?.cpu?.model || ''
  return model.length > 26 ? model.slice(0, 26) + '…' : model || '通用处理器'
})

const memSeg = computed(() => {
  const m = sys.value?.memory
  if (!m?.total_gb) return { used: 0, cache: 0, free: 0 }
  const used = Math.min(100, (m.used_gb / m.total_gb) * 100)
  const cache = Math.min(100 - used, (m.buff_cache_gb / m.total_gb) * 100)
  return { used, cache, free: Math.max(0, 100 - used - cache) }
})

watch(sys, (value) => {
  if (!value) return
  push(cpuHistory, Number(value.cpu?.percent ?? 0))
  push(memHistory, Number(value.memory?.percent ?? 0))
  push(rxHistory, Number(value.network?.rx_kbs ?? 0))
  push(txHistory, Number(value.network?.tx_kbs ?? 0))
})

function push(list, value) {
  list.value.push(value)
  if (list.value.length > HISTORY) list.value.splice(0, list.value.length - HISTORY)
}

function pickInterval(ms) {
  intervalMs.value = ms
  localStorage.setItem(STORAGE_KEY, String(ms))
  setAutoInterval(ms)
  if (ms) refresh()
}

function refresh() {
  run().catch(() => {})
}

function pctColor(pct) {
  if (pct >= 85) return '#f87171'
  if (pct >= 60) return '#fbbf24'
  return 'linear-gradient(90deg,#34d399,#059669)'
}

function tempColor(temp) {
  if (temp >= 85) return '#f87171'
  if (temp >= 65) return '#fbbf24'
  return '#34d399'
}

function loadPct(load) {
  const cores = sys.value?.cpu?.cores || 1
  return Math.min(100, (load / cores) * 100)
}

function fmtSpeed(kbs) {
  if (kbs >= 1024) return (kbs / 1024).toFixed(2) + ' MB/s'
  return kbs + ' KB/s'
}

function peakLabel(list) {
  const peak = list.length ? Math.max(...list) : 0
  return `峰值 ${fmtSpeed(peak)}`
}
</script>

<style scoped src="../../assets/admin.css"></style>
<style scoped src="../../assets/admin-monitor.css"></style>
