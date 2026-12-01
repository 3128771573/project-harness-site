<template>
  <div>
    <header class="page-head">
      <div>
        <h1>运行概览</h1>
        <p class="sub">
          账号统计与服务器状态
          <span v-if="updatedAt" class="meta">最近更新 {{ fmtTimeShort(updatedAt) }} · {{ intervalLabel }}</span>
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
          {{ refreshing ? '刷新中…' : '刷新' }}
        </button>
      </div>
    </header>

    <p v-if="error" class="error-text">
      {{ error }}
      <button class="btn" type="button" style="margin-left:10px" @click="refresh">重试</button>
    </p>

    <!-- KPI -->
    <section class="stat-grid">
      <div class="stat-card">
        <div class="stat-info">
          <div class="stat-label">用户总数</div>
          <div class="stat-value">{{ stats?.total_users ?? '—' }}</div>
          <div class="stat-hint">含管理员账号</div>
        </div>
        <div class="stat-icon blue">
          <svg viewBox="0 0 24 24"><path d="M16 11c1.66 0 2.99-1.34 2.99-3S17.66 5 16 5s-3 1.34-3 3 1.34 3 3 3zm-8 0c1.66 0 2.99-1.34 2.99-3S9.66 5 8 5 5 6.34 5 8s1.34 3 3 3zm0 2c-2.33 0-7 1.17-7 3.5V19h14v-2.5c0-2.33-4.67-3.5-7-3.5zm8 0c-.29 0-.62.02-.97.05 1.16.84 1.97 1.97 1.97 3.45V19h6v-2.5c0-2.33-4.67-3.5-7-3.5z"/></svg>
        </div>
      </div>

      <div class="stat-card">
        <div class="stat-info">
          <div class="stat-label">今日新增</div>
          <div class="stat-value">{{ stats?.today_new_users ?? '—' }}</div>
          <div class="stat-hint">今天 00:00 起</div>
        </div>
        <div class="stat-icon green">
          <svg viewBox="0 0 24 24"><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-2 15l-5-5 1.41-1.41L10 14.17l7.59-7.59L19 8l-9 9z"/></svg>
        </div>
      </div>

      <div class="stat-card">
        <div class="stat-info">
          <div class="stat-label">启用账号</div>
          <div class="stat-value">{{ stats?.active_users ?? '—' }}</div>
          <div class="stat-hint">可正常登录</div>
        </div>
        <div class="stat-icon violet">
          <svg viewBox="0 0 24 24"><path d="M20 2H4c-1.1 0-2 .9-2 2v18l4-4h14c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2zm-2 12H6v-2h12v2zm0-3H6V9h12v2zm0-3H6V6h12v2z"/></svg>
        </div>
      </div>

      <div class="stat-card">
        <div class="stat-info">
          <div class="stat-label">管理员</div>
          <div class="stat-value">{{ stats?.admin_users ?? '—' }}</div>
          <div class="stat-hint">含超级管理员</div>
        </div>
        <div class="stat-icon amber">
          <svg viewBox="0 0 24 24"><path d="M11.99 2C6.47 2 2 6.48 2 12s4.47 10 9.99 10C17.52 22 22 17.52 22 12S17.52 2 11.99 2zM12 20c-4.42 0-8-3.58-8-8s3.58-8 8-8 8 3.58 8 8-3.58 8-8 8zm.5-13H11v6l5.25 3.15.75-1.23-4.5-2.67z"/></svg>
        </div>
      </div>
    </section>

    <!-- 服务器健康 -->
    <section v-if="sys" class="monitor-hero">
      <div class="hero-head">
        <div class="hero-title">
          服务器状态
          <span v-if="sys && !error" class="live-badge"><span class="pulse-dot"></span>已连接</span><span v-else class="muted">{{ error ? '连接异常' : '正在连接' }}</span>
        </div>
        <div class="hero-meta">
          {{ sys?.system?.hostname || '—' }} · 已运行 {{ sys?.system?.uptime || '—' }} · {{ sys?.system?.os || '' }}
        </div>
      </div>

      <div class="gauges">
        <div class="gauge-tile">
          <GaugeRing :value="sys?.cpu?.percent ?? 0" label="CPU" :hint="`${sys?.cpu?.cores ?? 0} 核`" :size="108" :stroke="9" tone="accent" />
          <div class="facts">
            <div class="fact"><span>频率</span><b>{{ sys?.cpu?.freq || '—' }}</b></div>
            <div class="fact"><span>负载 1m</span><b>{{ sys?.cpu?.load?.[0] ?? '—' }}</b></div>
            <div class="fact"><span>负载 5m</span><b>{{ sys?.cpu?.load?.[1] ?? '—' }}</b></div>
          </div>
        </div>

        <div class="gauge-tile">
          <GaugeRing :value="sys?.memory?.percent ?? 0" label="内存" :hint="`${sys?.memory?.total_gb ?? 0} GB`" :size="108" :stroke="9" />
          <div class="facts">
            <div class="fact"><span>已用</span><b>{{ sys?.memory?.used_gb ?? '—' }} GB</b></div>
            <div class="fact"><span>可用</span><b>{{ sys?.memory?.available_gb ?? '—' }} GB</b></div>
            <div class="fact"><span>Swap</span><b>{{ sys?.memory?.swap_used_gb ?? '—' }} GB</b></div>
          </div>
        </div>

        <div class="gauge-tile">
          <GaugeRing :value="sys?.disk?.main?.percent ?? 0" label="磁盘" :hint="sys?.disk?.main?.mount || '/'" :size="108" :stroke="9" />
          <div class="facts">
            <div class="fact"><span>已用</span><b>{{ sys?.disk?.main?.used_gb ?? '—' }} GB</b></div>
            <div class="fact"><span>可用</span><b>{{ sys?.disk?.main?.free_gb ?? '—' }} GB</b></div>
            <div class="fact"><span>网络 ↓</span><b>{{ fmtSpeed(sys?.network?.rx_kbs) }}</b></div>
          </div>
        </div>
      </div>

      <div class="trend-box">
        <div class="trend-cell">
          <div class="trend-label"><span>CPU 使用率 · {{ windowLabel }}</span><b>{{ sys?.cpu?.percent ?? 0 }}%</b></div>
          <SparkLine :values="cpuHistory" :max="100" :height="42" color="#818cf8" />
        </div>
        <div class="trend-cell">
          <div class="trend-label"><span>内存使用率</span><b>{{ sys?.memory?.percent ?? 0 }}%</b></div>
          <SparkLine :values="memHistory" :max="100" :height="42" color="#34d399" />
        </div>
      </div>
    </section>

    <section v-if="!sys && !error" class="panel" role="status"><p class="muted">正在连接服务器，获取运行信息…</p></section>

    <!-- 快捷入口 -->
    <section class="panel">
      <div class="panel-title">快捷入口</div>
      <div class="quick-grid">
        <router-link v-for="q in QUICK" :key="q.to" :to="q.to" class="quick-card">
          <span class="qi" :style="{ background: q.bg }">
            <svg viewBox="0 0 24 24" style="width:17px;height:17px;fill:currentColor" v-html="q.icon"></svg>
          </span>
          <span>
            <div class="qt">{{ q.title }}</div>
            <div class="qs">{{ q.desc }}</div>
          </span>
        </router-link>
      </div>
    </section>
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
  { ms: 10000, label: '10s' },
  { ms: 30000, label: '30s' },
  { ms: 60000, label: '60s' },
  { ms: 0, label: '暂停' },
]

const STORAGE_KEY = 'harness-admin-dash-refresh'
const savedInterval = localStorage.getItem(STORAGE_KEY)
const stored = savedInterval === null ? NaN : Number(savedInterval)
const intervalMs = ref(INTERVALS.some(option => option.ms === stored) ? stored : 30000)

const HISTORY = 40
const cpuHistory = ref([])
const memHistory = ref([])

const { data, refreshing, error, updatedAt, run, setAutoInterval } = useRequest(
  async () => {
    const [{ data: stats }, { data: system }] = await Promise.all([
      api.get('/admin/stats'),
      api.get('/admin/system/status'),
    ])
    return { stats, system }
  },
  { interval: intervalMs.value || 0 },
)

const stats = computed(() => data.value?.stats ?? null)
const sys = computed(() => data.value?.system ?? null)

const intervalLabel = computed(() => {
  const found = INTERVALS.find((i) => i.ms === intervalMs.value)
  return found && found.ms ? `每 ${found.label} 刷新` : '自动刷新已暂停'
})

const windowLabel = computed(() => {
  if (!intervalMs.value) return '几分钟'
  const seconds = Math.round((HISTORY * intervalMs.value) / 1000)
  return seconds >= 60 ? `最近 ${Math.round(seconds / 60)} 分钟` : `最近 ${seconds} 秒`
})

const QUICK = [
  {
    to: '/admin/users',
    title: '用户管理',
    desc: '创建账号、设置权限与停用',
    bg: 'linear-gradient(135deg,#3b82f6,#2563eb)',
    icon: '<path d="M16 11c1.66 0 2.99-1.34 2.99-3S17.66 5 16 5s-3 1.34-3 3 1.34 3 3 3zm-8 0c1.66 0 2.99-1.34 2.99-3S9.66 5 8 5 5 6.34 5 8s1.34 3 3 3zm0 2c-2.33 0-7 1.17-7 3.5V19h14v-2.5c0-2.33-4.67-3.5-7-3.5zm8 0c-.29 0-.62.02-.97.05 1.16.84 1.97 1.97 1.97 3.45V19h6v-2.5c0-2.33-4.67-3.5-7-3.5z"/>',
  },
  {
    to: '/admin/visits',
    title: '访问记录',
    desc: 'IP / 路径 / 设备',
    bg: 'linear-gradient(135deg,#06b6d4,#0891b2)',
    icon: '<path d="M12 4.5C7 4.5 2.73 7.61 1 12c1.73 4.39 6 7.5 11 7.5s9.27-3.11 11-7.5c-1.73-4.39-6-7.5-11-7.5zm0 12.5a5 5 0 110-10 5 5 0 010 10zm0-8a3 3 0 100 6 3 3 0 000-6z"/>',
  },
  {
    to: '/admin/security',
    title: '登录记录',
    desc: '登录时间、设备与验证结果',
    bg: 'linear-gradient(135deg,#f59e0b,#d97706)',
    icon: '<path d="M12 1L3 5v6c0 5.55 3.84 10.74 9 12 5.16-1.26 9-6.45 9-12V5l-9-4zm-1 15l-4-4 1.41-1.41L11 13.17l4.59-4.58L17 10l-6 6z"/>',
  },
  {
    to: '/admin/audit',
    title: '审计日志',
    desc: '操作人、时间与变更结果',
    bg: 'linear-gradient(135deg,#8b5cf6,#7c3aed)',
    icon: '<path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8l-6-6zm2 16H8v-2h8v2zm0-4H8v-2h8v2zm-3-5V3.5L18.5 9H13z"/>',
  },
  {
    to: '/admin/system',
    title: '系统监控',
    desc: 'CPU / 内存 / 网络',
    bg: 'linear-gradient(135deg,#10b981,#059669)',
    icon: '<path d="M21 12h-2.09A7.01 7.01 0 0013 6.09V4h-2v2.09A7.01 7.01 0 005.09 12H3v2h2.09A7.01 7.01 0 0011 19.91V22h2v-2.09A7.01 7.01 0 0018.91 14H21v-2zm-9 5a5 5 0 110-10 5 5 0 010 10z"/>',
  },
  {
    to: '/admin/settings',
    title: '系统设置',
    desc: '站点名称 / 备案号',
    bg: 'linear-gradient(135deg,#64748b,#475569)',
    icon: '<path d="M19.14 12.94a7.07 7.07 0 000-1.88l2.03-1.58a.5.5 0 00.12-.64l-1.92-3.32a.5.5 0 00-.61-.22l-2.39.96a7.03 7.03 0 00-1.62-.94l-.36-2.54a.5.5 0 00-.5-.42h-3.84a.5.5 0 00-.5.42l-.36 2.54c-.58.24-1.12.55-1.62.94l-2.39-.96a.5.5 0 00-.61.22L2.65 8.84a.5.5 0 00.12.64l2.03 1.58a7.07 7.07 0 000 1.88l-2.03 1.58a.5.5 0 00-.12.64l1.92 3.32c.14.24.42.34.61.22l2.39-.96c.5.39 1.04.7 1.62.94l.36 2.54c.04.24.25.42.5.42h3.84c.25 0 .46-.18.5-.42l.36-2.54c.58-.24 1.12-.55 1.62-.94l2.39.96c.19.12.47.02.61-.22l1.92-3.32a.5.5 0 00-.12-.64l-2.03-1.58zM12 15.6A3.6 3.6 0 1112 8.4a3.6 3.6 0 010 7.2z"/>',
  },
]

watch(sys, (value) => {
  if (!value) return
  push(cpuHistory, Number(value.cpu?.percent ?? 0))
  push(memHistory, Number(value.memory?.percent ?? 0))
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

function fmtSpeed(kbs) {
  if (kbs == null) return '—'
  if (kbs >= 1024) return (kbs / 1024).toFixed(2) + ' MB/s'
  return kbs + ' KB/s'
}
</script>

<style scoped src="../../assets/admin.css"></style>
<style scoped src="../../assets/admin-monitor.css"></style>
<style scoped>
.stat-hint {
  margin-top: 6px;
  font-size: 11.5px;
  color: var(--admin-text-muted);
}
</style>
