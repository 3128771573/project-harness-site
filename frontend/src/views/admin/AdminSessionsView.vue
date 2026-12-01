<template>
  <div class="admin-sessions">
    <header class="security-page-heading admin-security-head"><div><h1>会话与安全</h1><p>查看活跃账号与登录会话，审查安全事件并按需强制下线。</p></div><button class="security-button" :disabled="loading" @click="load">{{ loading?'正在刷新…':'刷新记录' }}</button></header>
    <section class="security-metrics" aria-label="在线状态概览"><div v-for="item in metrics" :key="item.key"><span>{{ item.label }}</span><strong>{{ report?.summary?.[item.key] ?? '—' }}</strong><small>{{ item.note }}</small></div></section>
    <p class="security-caption">“在线”指最近 5 分钟发送过心跳的有效会话，是活跃度估计。可见页面约 30 秒检查一次；离线、后台标签和网络故障会影响统计。数据每 30 秒在本页可见时刷新。</p>
    <div class="admin-security-tabs" role="group" aria-label="安全工作区"><button :aria-pressed="tab==='sessions'" @click="pickTab('sessions')">会话管理</button><button :aria-pressed="tab==='audit'" @click="pickTab('audit')">安全审计</button><router-link to="/admin/security">登录成功与失败记录 ↗</router-link></div>
    <p v-if="error" class="security-error" role="alert">{{ error }} <button @click="load">重试</button></p>
    <template v-if="tab==='sessions'">
      <form class="security-filter" @submit.prevent="search"><input v-model="query" aria-label="搜索会话账号或 IP" placeholder="搜索账号或 IP…" maxlength="80"/><label><input v-model="onlineOnly" type="checkbox" @change="changeFilters"/>仅近 5 分钟活跃</label><label><input v-model="includeInactive" type="checkbox" @change="changeFilters"/>包含历史会话</label><button class="security-button" :disabled="loading">搜索</button></form>
      <div class="security-columns"><section class="security-panel"><header><div><h2>登录会话</h2></div><span class="security-caption">{{ report?.total ?? '—' }} 条</span></header><p v-if="!report?.items?.length" class="security-empty">{{ loading?'正在读取…':'没有匹配的会话。' }}</p><article v-for="session in report?.items||[]" :key="session.id" class="security-session" :class="{chosen:selected?.id===session.id}"><button class="security-session-main" @click="selected=session"><span class="security-device-icon" aria-hidden="true">◈</span><span><strong>{{ session.username }} <b v-if="session.current">当前管理会话</b><b v-else>{{ session.online?'近 5 分钟活跃':session.active?'有效会话':'已结束' }}</b></strong><small>{{ session.device }} · {{ session.location?.label || '地区未知' }}</small><small>{{ session.last_ip || session.ip || '未知 IP' }} · {{ securityTime(session.last_seen_at) }}</small><em v-if="riskLabel(session)">{{ riskLabel(session) }} · 需要结合本人操作核实</em></span></button><button class="security-button" :disabled="!session.active||session.current||!!busy" @click="kick(session)">下线</button></article><div class="security-pagination"><span>第 {{ report?.page || 1 }} / {{ Math.max(1,Math.ceil((report?.total||0)/20)) }} 页</span><button class="security-button" :disabled="loading||(report?.page||1)<=1" @click="goSessions((report?.page||1)-1)">上一页</button><button class="security-button" :disabled="loading||(report?.page||1)*20>=(report?.total||0)" @click="goSessions((report?.page||1)+1)">下一页</button></div></section>
        <aside class="security-panel security-detail"><h2>会话详情</h2><template v-if="selected"><SecurityRegionMap :location="selected.location"/><dl><div><dt>账号</dt><dd>{{ selected.username }}</dd></div><div><dt>登录 IP</dt><dd>{{ selected.ip || '未知' }}</dd></div><div><dt>最近 IP</dt><dd>{{ selected.last_ip || '未知' }}</dd></div><div><dt>设备</dt><dd>{{ selected.device }}</dd></div><div><dt>登录时间</dt><dd>{{ securityTime(selected.created_at) }}</dd></div><div><dt>最近活跃</dt><dd>{{ securityTime(selected.last_seen_at) }}</dd></div><div><dt>有效期至</dt><dd>{{ securityTime(selected.expires_at) }}</dd></div></dl><button v-if="selected.last_ip||selected.ip" class="security-button ip-select" @click="selectIP">按这个 IP 下线现有会话</button></template><p v-else class="security-empty">选择会话查看详情。</p></aside>
      </div>
      <section ref="ipPanel" class="security-panel"><header><div><h2>按 IP 强制下线</h2><p>匹配登录 IP 或最近 IP 的现有会话。此操作不封禁 IP，也不会阻止之后重新登录；默认保留当前管理会话。</p></div></header><form class="security-form security-ip-form" @submit.prevent="kickIP"><label>目标 IP<input v-model.trim="ipForm.ip" required maxlength="45" placeholder="IPv4 或 IPv6 地址" /></label><label>操作原因<input v-model.trim="ipForm.reason" required maxlength="200" placeholder="请说明这次操作的依据" /></label><label>验证当前密码<input v-model="ipForm.password" required type="password" autocomplete="current-password" maxlength="128" /></label><label class="security-ip-checkbox"><input v-model="ipForm.include_current" type="checkbox"/>同时结束当前管理会话</label><button class="security-button primary" :disabled="!!busy">核对并下线</button></form></section>
    </template>
    <div v-else class="security-columns"><section class="security-panel"><header><div><h2>账号安全事件</h2></div><span class="security-caption">{{ audit?.total ?? '—' }} 条</span></header><p v-if="!audit?.items?.length" class="security-empty">暂无安全事件。</p><button v-for="event in audit?.items||[]" :key="event.id" class="security-audit-row" @click="selectedEvent=event"><span class="security-event-dot" :class="{warning:!event.success||event.context?.reasons?.includes('region_changed')}"/><span><strong>{{ eventNames[event.action]||event.action }}</strong><small>{{ event.actor }} · {{ event.ip || '未知 IP' }}<template v-if="event.context?.login?.location?.label"> · {{ event.context.login.location.label }}</template></small><small>{{ securityTime(event.created_at) }}</small></span><span>↗</span></button><div class="security-pagination"><span>第 {{ audit?.page || 1 }} 页</span><button class="security-button" :disabled="loading||(audit?.page||1)<=1" @click="goAudit((audit?.page||1)-1)">上一页</button><button class="security-button" :disabled="loading||(audit?.page||1)*20>=(audit?.total||0)" @click="goAudit((audit?.page||1)+1)">下一页</button></div></section><aside class="security-panel security-detail"><h2>事件详情</h2><template v-if="selectedEvent"><SecurityRegionMap v-if="selectedEvent.context?.login?.location||selectedEvent.context?.location" :location="selectedEvent.context.login?.location||selectedEvent.context.location"/><dl><div><dt>事件</dt><dd>{{ eventNames[selectedEvent.action]||selectedEvent.action }}</dd></div><div><dt>操作账号</dt><dd>{{ selectedEvent.actor }}</dd></div><div><dt>操作 IP</dt><dd>{{ selectedEvent.ip || '未知' }}</dd></div><div><dt>时间</dt><dd>{{ securityTime(selectedEvent.created_at) }}</dd></div><div><dt>结果</dt><dd>{{ selectedEvent.success?'已记录':'验证失败' }}</dd></div><div v-if="selectedEvent.context?.count!==undefined"><dt>撤销会话</dt><dd>{{ selectedEvent.context.count }}</dd></div><div v-if="selectedEvent.context?.note||selectedEvent.context?.reason"><dt>原因</dt><dd>{{ selectedEvent.context.note||selectedEvent.context.reason }}</dd></div><div v-if="selectedEvent.context?.reasons?.length"><dt>变化提示</dt><dd>{{ selectedEvent.context.reasons.map(r=>riskNames[r]||r).join('、') }}</dd></div></dl><div v-if="selectedEvent.context?.previous" class="security-previous"><h3>此前一次登录</h3><p>{{ selectedEvent.context.previous.location?.label || '地区未知' }}<br/>{{ selectedEvent.context.previous.ip }}<br/>{{ selectedEvent.context.previous.device }}<br/>{{ securityTime(selectedEvent.context.previous.time) }}</p></div></template><p v-else class="security-empty">选择一条事件查看记录。地区与设备变化只作提示，不直接判定盗号。</p></aside></div>
  </div>
</template>
<script setup>
import { computed,onMounted,onBeforeUnmount,reactive,ref } from 'vue'
import { useRoute,useRouter } from 'vue-router'
import api from '../../api/client'
import SecurityRegionMap from '../../components/SecurityRegionMap.vue'
import { securityTime,eventNames,riskLabel,riskNames } from '../../utils/security'
import { confirmAction } from '../../stores/confirm'
import { errorText,toast } from '../../stores/toast'
const route=useRoute(),router=useRouter(),tab=ref(route.query.tab==='audit'?'audit':'sessions'),report=ref(null),audit=ref(null),selected=ref(null),selectedEvent=ref(null),loading=ref(false),busy=ref(''),error=ref(''),page=ref(1),auditPage=ref(1),query=ref(''),appliedQuery=ref(''),includeInactive=ref(false),onlineOnly=ref(false),ipPanel=ref(null)
const ipForm=reactive({ip:'',reason:'',password:'',include_current:false})
const metrics=[{key:'online_users',label:'活跃账号',note:'最近 5 分钟'},{key:'online_sessions',label:'活跃会话',note:'有效登录且有近期心跳'},{key:'valid_sessions',label:'有效会话',note:'不等于在线人数'},{key:'online_ips',label:'活跃来源 IP',note:'共用网络会合并计数'}]
let timer,controller,alive=true,generation=0
async function load(){
  clearTimeout(timer)
  const id=++generation,requestedPage=page.value,requestedAuditPage=auditPage.value
  controller?.abort();controller=new AbortController();loading.value=true;error.value=''
  const results=await Promise.allSettled([
    api.get('/admin/sessions',{params:{q:appliedQuery.value,page:requestedPage,include_inactive:includeInactive.value,online_only:onlineOnly.value},signal:controller.signal}),
    api.get('/admin/session-audit',{params:{page:requestedAuditPage},signal:controller.signal})
  ])
  if(!alive||id!==generation)return
  results.forEach((r,index)=>{
    if(r.status==='rejected'){if(r.reason.code!=='ERR_CANCELED')error.value=errorText(r.reason,'安全记录读取失败');return}
    if(index===0){report.value={...r.value.data,page:requestedPage};selected.value=report.value.items.find(s=>s.id===selected.value?.id)||report.value.items[0]||null}
    else{audit.value={...r.value.data,page:requestedAuditPage};selectedEvent.value=audit.value.items.find(e=>e.id===selectedEvent.value?.id)||audit.value.items[0]||null}
  })
  loading.value=false;if(!document.hidden)timer=setTimeout(load,30000)
}
function search(){if(loading.value)return;appliedQuery.value=query.value.trim();page.value=1;load()}
function changeFilters(){page.value=1;load()}
function goSessions(value){if(loading.value)return;page.value=value;load()}
function goAudit(value){if(loading.value)return;auditPage.value=value;load()}
async function pickTab(value){tab.value=value;await router.replace({query:value==='audit'?{tab:'audit'}:{}})}
async function kick(session){
  if(busy.value||session.current||!session.active)return
  busy.value=session.id
  try{
    if(!await confirmAction({title:`让 ${session.username} 的此会话下线？`,message:`${session.device} · ${session.last_ip||session.ip||'未知 IP'}。访问与刷新凭证将在后续请求中被拒绝，操作将写入审计。`,label:'确认下线',danger:true}))return
    await api.post(`/admin/sessions/${session.id}/revoke`,{reason:'超管在会话管理中强制下线'});toast('会话已下线','success');await load()
  }catch(e){error.value=errorText(e,'下线失败')}
  finally{busy.value=''}
}
function selectIP(){ipForm.ip=selected.value.last_ip||selected.value.ip;ipPanel.value?.scrollIntoView({block:'center',behavior:'instant'});ipPanel.value?.querySelector('input')?.focus({preventScroll:true})}
async function kickIP(){
  if(busy.value)return
  busy.value='ip'
  const submitted={...ipForm}
  try{
    if(!await confirmAction({title:'按 IP 结束现有会话？',message:`将匹配 ${submitted.ip} 的登录或最近 IP。${submitted.include_current?'包含当前管理会话，你可能需要重新登录。':'保留当前管理会话。'}之后的新登录不会被封禁，操作原因会写入审计。`,label:'确认按 IP 下线',danger:true}))return
    const {data}=await api.post('/admin/sessions/revoke-ip',submitted);toast(`已结束 ${data.revoked} 个会话`,'success');await load()
  }catch(e){error.value=errorText(e,'按 IP 下线失败')}
  finally{ipForm.password='';busy.value=''}
}
function presence(){clearTimeout(timer);if(!document.hidden)load()}
onMounted(()=>{load();document.addEventListener('visibilitychange',presence)});onBeforeUnmount(()=>{alive=false;clearTimeout(timer);controller?.abort();document.removeEventListener('visibilitychange',presence)})
</script>
<style scoped src="../../assets/security-sessions.css"></style>
<style scoped>
.admin-sessions{max-width:1260px;margin:auto}.admin-security-head{display:flex;align-items:center;justify-content:space-between;gap:20px}.security-metrics{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:17px;margin-bottom:16px}.security-metrics>div{padding:24px;border:1px solid var(--border-color);border-radius:15px;background:var(--bg-card)}.security-metrics span{font-size:11px;color:var(--text-secondary)}.security-metrics strong{display:block;font:38px var(--font-mono);letter-spacing:-.06em;margin:16px 0}.security-metrics small{font-size:10px;color:var(--text-muted);line-height:1.8}.admin-security-tabs{display:flex;align-items:center;gap:7px;margin:27px 0 22px;flex-wrap:wrap}.admin-security-tabs button{border:1px solid var(--border-color);border-radius:9px;padding:11px 16px;background:var(--bg-card);color:var(--text-secondary);font-size:12px;cursor:pointer}.admin-security-tabs button[aria-pressed=true]{color:var(--primary-color);background:var(--bg-active);border-color:transparent}.admin-security-tabs a{margin-left:auto;font-size:11px;color:var(--text-muted)}.security-filter{display:flex;gap:17px;align-items:center;flex-wrap:wrap;margin-bottom:22px}.security-filter>input{max-width:300px;flex:1;min-width:160px}.security-filter label{display:flex;gap:7px;align-items:center;font-size:11px;color:var(--text-secondary)}.security-filter label input{width:14px;accent-color:var(--primary-color)}.security-pagination{display:flex;align-items:center;justify-content:flex-end;gap:10px;font-size:10px;color:var(--text-muted);margin-top:22px}.security-pagination>span{margin-right:auto}.ip-select{margin-top:20px;white-space:normal;width:100%}.security-ip-form{display:grid;grid-template-columns:1fr 1.3fr 1fr;gap:18px;align-items:end}.security-form label{display:flex;flex-direction:column;gap:9px;font-size:12px;color:var(--text-secondary)}.security-form .security-ip-checkbox{flex-direction:row;align-items:center;gap:7px;font-size:11px;grid-column:span 2}.security-ip-checkbox input{width:15px;height:15px;accent-color:var(--primary-color)}.security-audit-row{display:flex;align-items:start;gap:13px;padding:19px 0;width:100%;border:0;border-top:1px solid var(--border-color);background:none;color:var(--text-primary);text-align:left;cursor:pointer}.security-audit-row>span:nth-child(2){flex:1;min-width:0}.security-audit-row strong{font-size:13px;font-weight:500}.security-audit-row small{display:block;font-size:10px;color:var(--text-muted);line-height:1.9;margin-top:6px;overflow-wrap:anywhere}.security-previous{border:1px solid var(--border-color);padding:16px;border-radius:10px;margin-top:22px}.security-previous h3{font-size:12px;font-weight:550}.security-previous p{font-size:11px;line-height:2;color:var(--text-secondary);margin-top:9px}@media(max-width:1050px){.security-metrics{grid-template-columns:repeat(2,minmax(0,1fr))}.security-ip-form{grid-template-columns:1fr 1fr}.security-ip-form>label:nth-child(3){grid-column:span 2}}@media(max-width:600px){.security-metrics{gap:12px}.security-metrics>div{padding:19px}.security-metrics strong{font-size:32px}.admin-security-head{align-items:start}.admin-security-tabs a{width:100%;margin:12px 0 0}.security-ip-form{grid-template-columns:1fr}.security-ip-form>label:nth-child(3),.security-form .security-ip-checkbox{grid-column:span 1}.security-filter>input{max-width:none;width:100%;flex-basis:100%}.security-metrics small{font-size:9px}}
</style>
