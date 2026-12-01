<template>
  <div class="status-page"><header><router-link to="/">Harness<span>运行状态</span></router-link><ThemeSwitcher /></header><main>
    <div class="status-intro"><div><h1>网站运行状态</h1><p>服务检查结果、维护通知和最近七天的采样记录。</p></div><div class="status-clock"><span>北京时间</span><time>{{ time }}</time><small>{{ date }}</small></div></div>
    <section class="status-banner" :class="overall"><span class="status-indicator"/><div><h2>{{ title }}</h2><p>{{ detail }}</p></div><button :disabled="loading" @click="load">{{ loading?'检查中…':'刷新检查 ↻' }}</button></section>
    <section v-if="report?.maintenance" class="status-maintenance"><span>维护通知</span><h2>{{ report.maintenance.title }}</h2><p>{{ report.maintenance.reason }}</p><small>{{ report.maintenance.ends_at ? `预计结束 ${securityTime(report.maintenance.ends_at)}` : '恢复时间以实际验证结果为准' }}</small></section>
    <div class="status-overview"><article><span>当前进程连续运行</span><strong>{{ uptime }}</strong><small>从本次应用启动计算，重启后归零</small></article><article><span>最近内部检查</span><strong class="status-check-time">{{ report?.checked_at ? securityTime(report.checked_at) : '等待首个样本' }}</strong><small>约每 60 秒采样；超过 180 秒视为过期</small></article></div>
    <section class="status-components"><header><h2>服务检查</h2></header><article v-for="component in components" :key="component.key"><div><h3>{{ component.name }}</h3><p>{{ notes[component.key] }}</p></div><span :class="component.status"><i/>{{ names[component.status] || '尚未确认' }}</span></article></section>
    <section class="status-history"><header><h2>最近七天的检查记录</h2><span>北京时间</span></header><div class="status-days"><article v-for="day in report?.history || []" :key="day.date" :class="{empty:!day.samples,issue:day.issues}"><span>{{ day.date.slice(5) }}</span><div class="status-day-mark"/><strong>{{ day.samples ? `${day.passed} 正常` : '暂无样本' }}</strong><small>{{ day.issues ? `${day.issues} 异常样本` : day.samples ? '已收到的检查样本' : '未采样时段未知' }}</small></article></div><p>{{ report?.measurement || '尚未取得历史样本。' }} 页面与 API 使用同一基础设施，完整公网可用率还需要独立外部监测。</p></section>
    <div class="status-notes"><span>检查范围</span><p>本页只公开汇总状态，不展示用户、IP、服务器地址或内部日志。连接失败或样本过期时显示“无法确认”。附件检查反映目录权限与存储空间；应用检查为内部自检，不代表公网端到端可达。</p><router-link to="/docs">网站说明 ↗</router-link></div>
  </main></div>
</template>
<script setup>
import { computed,onMounted,onBeforeUnmount,ref } from 'vue'
import ThemeSwitcher from '../components/ThemeSwitcher.vue'
import { securityTime } from '../utils/security'
const report=ref(null),loading=ref(false),connected=ref(null),clock=ref(Date.now()),lastReceived=ref(0)
const names={operational:'正常',degraded:'需要留意',unavailable:'异常',unknown:'尚未确认'},notes={api:'应用进程内部自检',database:'连接与基本查询',storage:'目录可用性与空间余量',ip_database:'本地 IPv4 / IPv6 数据文件'}
let controller,timer,tick,generation=0,disposed=false
const fresh=computed(()=>connected.value===true&&!report.value?.stale&&clock.value-lastReceived.value+Date.parse(report.value?.server_time)-Date.parse(report.value?.checked_at)<180000)
const components=computed(()=>{const rows=report.value?.components||Object.entries({api:'应用进程',database:'数据服务',storage:'附件存储',ip_database:'登录地区查询'}).map(([key,name])=>({key,name,status:'unknown'}));return rows.map(r=>({...r,status:fresh.value?r.status:'unknown'}))})
const overall=computed(()=>!fresh.value?'unknown':report.value?.maintenance?'maintenance':components.value.some(c=>c.status!=='operational')?'degraded':'operational')
const title=computed(()=>({unknown:loading.value&&!report.value?'正在取得运行状态':'暂时无法确认服务状态',maintenance:'网站正在维护',degraded:'部分服务需要留意',operational:'当前检查的服务运行正常'}[overall.value]))
const detail=computed(()=>loading.value&&!report.value?'正在获取最近一次检查结果。':!fresh.value?'检查失败或样本已过期。请稍后刷新；旧样本仅供参考。':report.value?.maintenance?'维护期间部分页面暂不可用，详情见下方通知。':'以下结果来自最近一次内部检查，未采样时段不作正常推定。')
const time=computed(()=>new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false}).format(clock.value)),date=computed(()=>new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',dateStyle:'full'}).format(clock.value))
const uptime=computed(()=>{if(!fresh.value)return '—';const seconds=report.value.process_uptime_seconds+Math.floor((clock.value-lastReceived.value)/1000);return `${Math.floor(seconds/86400)}天 ${Math.floor(seconds%86400/3600)}时 ${Math.floor(seconds%3600/60)}分`})
async function load(){clearTimeout(timer);controller?.abort();controller=new AbortController();const turn=++generation;loading.value=true;const timeout=setTimeout(()=>controller?.abort(),8000);try{const r=await fetch('/api/v1/system/status',{cache:'no-store',signal:controller.signal});if(!r.ok)throw new Error('Unavailable');const data=await r.json();if(turn!==generation||disposed)return;report.value=data;connected.value=true;lastReceived.value=Date.now()}catch{if(turn===generation&&!disposed)connected.value=false}finally{clearTimeout(timeout);if(turn===generation&&!disposed){loading.value=false;timer=setTimeout(()=>{if(!document.hidden)load()},60000)}}}
function visible(){if(!document.hidden)load()}
onMounted(()=>{load();tick=setInterval(()=>clock.value=Date.now(),1000);document.addEventListener('visibilitychange',visible);window.addEventListener('online',visible)})
onBeforeUnmount(()=>{disposed=true;generation++;controller?.abort();clearTimeout(timer);clearInterval(tick);document.removeEventListener('visibilitychange',visible);window.removeEventListener('online',visible)})
</script>
<style scoped src="../assets/public-status.css"></style>
