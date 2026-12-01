<template>
  <WorkspaceLayout>
    <header class="space-heading"><div><h1>{{ greeting }}，{{ account.name }}</h1><p>账号与登录概览<span class="heading-date">{{ today }}</span></p></div><router-link to="/settings" class="space-button">编辑个人资料 <AppIcon name="arrow" /></router-link></header>
    <div v-if="error" class="space-notice error" role="alert">{{ error }}<button @click="load">重新加载</button></div>
    <div v-if="loading" class="space-stats" aria-label="正在加载空间信息"><div v-for="n in 3" :key="n" class="space-card skeleton-card"><span class="skeleton-line"></span><span class="skeleton-line short"></span></div></div>
    <template v-else>
      <section class="space-stats" aria-label="账号概览">
        <div class="space-card metric"><div class="metric-label"><AppIcon name="user" />账号身份</div><strong>{{ account.roleLabel }}</strong><small>@{{ account.user?.username || '—' }}</small></div>
        <div class="space-card metric"><div class="metric-label"><AppIcon name="clock" />账号使用时长</div><strong>{{ joinedDays }}<span>天</span></strong><small>{{ fmtDate(account.user?.created_time) }} 加入</small></div>
        <div class="space-card metric"><div class="metric-label"><AppIcon name="monitor" />有效登录会话</div><strong>{{ sessionsError ? '—' : activeSessions.length }}<span>个</span></strong><router-link to="/settings?tab=devices">查看登录设备 →</router-link></div>
      </section>
      <div class="space-columns">
        <section class="space-card profile-card"><div class="section-top"><h2>个人资料</h2></div><div class="profile-identity"><img v-if="account.user?.avatar" :src="account.user.avatar" @error="useAvatarFallback" class="profile-avatar" alt="个人头像" /><span v-else class="profile-avatar placeholder">{{ initial(account.name) }}</span><div><h3>{{ account.name }}</h3><p>@{{ account.user?.username || '—' }}</p></div></div><p class="profile-bio">{{ account.user?.bio || '尚未填写个人介绍' }}</p><div class="profile-meta"><span>账号 ID</span><code>{{ account.user?.uid || '—' }}</code></div><router-link to="/settings" class="space-text-link">编辑资料 <AppIcon name="arrow" /></router-link></section>
        <section class="space-card explore-card"><h2>快捷入口</h2><div class="shortcut-list"><router-link v-if="site.public_interactions_enabled" to="/demo"><span class="shortcut-icon"><AppIcon name="activity" /></span><div><b>展示与实验</b><small>引力、绘画、编曲与时钟</small></div><AppIcon name="arrow" /></router-link><router-link to="/settings?tab=security"><span class="shortcut-icon"><AppIcon name="shield" /></span><div><b>账号安全</b><small>修改密码，管理登录设备</small></div><AppIcon name="arrow" /></router-link><router-link v-if="account.isSuperAdmin" to="/records"><span class="shortcut-icon"><AppIcon name="layers"/></span><div><b>订单工作台</b><small>独立处理订单、发货与客户签收</small></div><AppIcon name="arrow"/></router-link><router-link v-if="account.isAdmin" to="/admin/website"><span class="shortcut-icon"><AppIcon name="grid" /></span><div><b>管理后台</b><small>用户、站点与运行记录</small></div><AppIcon name="arrow" /></router-link></div></section>
      </div>
      <section class="space-card activity-card"><div class="section-top"><div><h2>最近登录</h2><p class="section-description">最近 5 次登录结果、设备与时间。</p></div><router-link to="/settings?tab=devices" class="space-text-link">全部记录 <AppIcon name="arrow" /></router-link></div><p v-if="logsError" class="space-notice error" role="alert">{{ logsError }}<button @click="load">重试</button></p><div v-else-if="!logs.length" class="space-empty"><AppIcon name="clock" /><p>暂时没有登录记录</p></div><div v-for="log in logs.slice(0, 5)" v-else :key="log.id" class="device-row"><span class="device-icon"><AppIcon name="monitor" /></span><div class="device-copy"><b>{{ log.device || '未知设备' }}</b><span>{{ log.ip || '未知地址' }} · {{ fmtDateTime(log.created_time) }}</span></div><span class="space-badge" :class="log.success ? 'success' : 'danger'">{{ log.success ? '登录成功' : '登录失败' }}</span></div></section>
    </template>
  </WorkspaceLayout>
</template>
<script setup>
import { useAvatarFallback } from '../utils/avatarFallback'
import { computed, onMounted, ref } from 'vue'
import WorkspaceLayout from '../layouts/WorkspaceLayout.vue'
import AppIcon from '../components/AppIcon.vue'
import { useAccountStore } from '../stores/account'
import { fmtDate, fmtDateTime, initial } from '../utils/format'
import { errorText } from '../stores/toast'
import api from '../api/client'
import { useSiteStore } from '../stores/site'
const site = useSiteStore()
const account = useAccountStore()
const loading = ref(true), error = ref(''), logsError = ref(''), sessionsError = ref(''), logs = ref([]), sessions = ref([])
const hour = Number(new Intl.DateTimeFormat('en-GB', { timeZone:'Asia/Shanghai', hour:'2-digit', hourCycle:'h23' }).format(new Date()))
const greeting = hour < 6 ? '夜深了' : hour < 12 ? '早上好' : hour < 18 ? '下午好' : '晚上好'
const today = new Intl.DateTimeFormat('zh-CN', { timeZone:'Asia/Shanghai', month:'long', day:'numeric', weekday:'long' }).format(new Date())
const joinedDays = computed(() => account.user?.created_time ? Math.max(1,Math.floor((Date.now()-new Date(account.user.created_time))/86400000)+1) : '—')
const activeSessions = computed(() => sessions.value.filter(s => !s.revoked && new Date(s.expires_at).getTime() > Date.now()))
async function load() {
  if (loading.value && logs.value.length) return
  loading.value = true; error.value = ''; logsError.value = ''; sessionsError.value = ''
  const results = await Promise.allSettled([account.load(true), api.get('/user/login-logs'), api.get('/user/sessions')])
  if (results[0].status === 'rejected') error.value = errorText(results[0].reason,'个人资料加载失败')
  if (results[1].status === 'fulfilled') logs.value = results[1].value.data.items; else logsError.value = '登录记录暂时无法加载，请重试。'
  if (results[2].status === 'fulfilled') sessions.value = results[2].value.data; else sessionsError.value = '登录设备暂时无法加载'
  loading.value = false
}
onMounted(load)
</script>
<style scoped src="../assets/space.css"></style>
<style scoped>
.explore-card>h2{font-size:20px;margin:0;letter-spacing:-.02em}.shortcut-list{margin-top:18px}.space-heading h1{margin-top:0}
</style>
