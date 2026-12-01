<template>
  <div class="account-session-panel">
    <p v-if="error" class="security-error" role="alert">{{ error }} <button :disabled="loading||saving||!!busy" @click="load">重试</button></p>
    <section class="security-panel"><header><div><h2>登录保护</h2><p>选择账号是否允许多个登录会话。开启单会话后，新的登录会结束旧会话。</p></div><button class="security-switch" role="switch" :aria-checked="draftSingle" :disabled="!loaded||loading||saving||!!busy" aria-label="只允许一个登录会话" @click="draftSingle=!draftSingle"><span/>{{ draftSingle ? '单会话' : '允许多端' }}</button></header><form v-if="loaded && draftSingle!==single" class="security-policy-form" @submit.prevent="savePolicy"><label>验证当前密码<input v-model="password" type="password" autocomplete="current-password" required maxlength="128" /></label><button class="security-button primary" :disabled="loading||saving||!!busy||!password">{{ saving ? '正在保存…' : '保存登录策略' }}</button><button type="button" class="security-button" :disabled="saving||!!busy" @click="cancelPolicy">取消修改</button><p>{{ draftSingle ? '保存后保留当前会话，其他设备会被退出。' : '保存后允许多端登录；此前已退出的设备不会自动恢复。' }}</p></form></section>
    <div class="security-columns"><section class="security-panel"><header><div><h2>登录会话 <span class="security-count">{{ active.length }}</span></h2><p>每个浏览器登录形成一个会话；同一浏览器的标签页可能共用会话。</p></div><button class="security-button" :disabled="loading||saving||!!busy" @click="load">{{ loading?'加载中…':'刷新' }}</button></header><p v-if="loading&&!sessions.length" class="security-empty">正在读取会话…</p><p v-else-if="!active.length" class="security-empty">暂时没有可显示的有效会话。</p><article v-for="session in active" :key="session.id" class="security-session" :class="{chosen:selected?.id===session.id}"><button class="security-session-main" @click="selected=session"><span class="security-device-icon" aria-hidden="true">◈</span><span><strong>{{ session.device }} <b v-if="session.current">当前会话</b></strong><small>{{ session.location?.label || '地区未知' }}</small><small>{{ session.last_ip || session.ip || '未知 IP' }} · {{ session.online?'近 5 分钟活跃':`最近活跃 ${securityTime(session.last_seen_at)}` }}</small><em v-if="riskLabel(session)">{{ riskLabel(session) }} · 仅作提示</em></span></button><button class="security-button" :disabled="loading||saving||!!busy" @click="revoke(session)">{{ busy===session.id?'处理中…':'退出会话' }}</button></article><p class="security-caption">退出后，旧令牌在下一次受保护请求时失效。可见页面约每 30 秒检查；后台或断网期间会延迟提示。</p><button type="button" class="security-button" :disabled="loading||saving||!!busy||!loaded" @click="logoutAll">退出所有会话</button> <router-link class="security-text-link" to="/settings?tab=security">修改账号密码 →</router-link></section>
      <aside class="security-panel security-detail"><h2>{{ selected?.current?'当前登录':'会话详情' }}</h2><template v-if="selected"><SecurityRegionMap :location="selected.location"/><dl><div><dt>设备</dt><dd>{{ selected.device }}</dd></div><div><dt>登录 IP</dt><dd>{{ selected.ip || '未知' }}</dd></div><div v-if="selected.last_ip!==selected.ip"><dt>最近 IP</dt><dd>{{ selected.last_ip || '未知' }}</dd></div><div><dt>登录时间</dt><dd>{{ securityTime(selected.created_at) }}</dd></div><div><dt>最近活跃</dt><dd>{{ securityTime(selected.last_seen_at) }}</dd></div><div><dt>失效时间</dt><dd>{{ securityTime(selected.expires_at) }}</dd></div></dl></template><p v-else class="security-empty">选择一个会话查看网络与登录详情。</p></aside>
    </div>
    <section class="security-panel"><header><div><h2>近期安全记录</h2><p>查看近期已记录的登录、网络变化、登录策略与下线操作。</p></div></header><p v-if="!events.length" class="security-empty">暂无安全记录。</p><div v-for="event in events.slice(0,showAll?50:8)" :key="event.id" class="security-event"><span class="security-event-dot" :class="{warning:!event.success||event.context?.reasons?.includes('region_changed')}"/><span><strong>{{ eventNames[event.action]||event.action }}</strong><small>{{ event.context?.login?.location?.label || event.context?.location?.label || event.context?.note || event.context?.reason || event.actor }}<template v-if="event.ip"> · {{ event.ip }}</template></small></span><time>{{ securityTime(event.created_at) }}</time></div><button v-if="events.length>8" class="security-button" @click="showAll=!showAll">{{ showAll?'收起':'查看更多记录' }}</button></section>
  </div>
</template>
<script setup>
import { computed, onMounted, onBeforeUnmount, ref } from 'vue'
import api from '../api/client'
import SecurityRegionMap from './SecurityRegionMap.vue'
import { securityTime,eventNames,riskLabel } from '../utils/security'
import { confirmAction } from '../stores/confirm'
import { toast,errorText } from '../stores/toast'
import { endSession } from '../stores/sessionNotice'
const single=ref(false),draftSingle=ref(false),password=ref(''),loaded=ref(false),loading=ref(false),saving=ref(false),busy=ref(''),sessions=ref([]),selected=ref(null),events=ref([]),error=ref(''),showAll=ref(false)
const active=computed(()=>sessions.value.filter(s=>s.active))
let controller,disposed=false
async function load(){if(loading.value)return;loading.value=true;error.value='';controller=new AbortController();const results=await Promise.allSettled(['/preferences','/sessions','/events'].map(path=>api.get('/user/security'+path,{signal:controller.signal})));if(disposed)return;for(let i=0;i<results.length;i++){const r=results[i];if(r.status==='rejected'){if(r.reason.code!=='ERR_CANCELED')error.value=errorText(r.reason,'安全信息读取失败');continue}if(i===0){const hasDraft=loaded.value&&draftSingle.value!==single.value;single.value=r.value.data.single_session;if(!hasDraft)draftSingle.value=single.value;loaded.value=true}else if(i===1){sessions.value=r.value.data.items;selected.value=sessions.value.find(s=>s.id===selected.value?.id)||sessions.value.find(s=>s.current)||sessions.value[0]||null}else events.value=r.value.data.items}loading.value=false}
function cancelPolicy(){draftSingle.value=single.value;password.value=''}
async function savePolicy(){
  if(loading.value||saving.value||busy.value||!password.value)return
  saving.value=true
  const submitted={single_session:draftSingle.value,password:password.value}
  try{
    if(!await confirmAction({title:submitted.single_session?'开启单会话保护？':'允许多端登录？',message:submitted.single_session?'当前会话会保留，其他现有会话将立即被撤销。':'新的登录将不再自动结束其他会话。',label:'保存策略'}))return
    const {data}=await api.put('/user/security/preferences',submitted)
    single.value=data.single_session;draftSingle.value=single.value
    toast('登录策略已更新','success');await load()
  }catch(e){error.value=errorText(e,'策略保存失败')}
  finally{password.value='';saving.value=false}
}
async function revoke(session){
  if(loading.value||saving.value||busy.value)return
  busy.value=session.id
  try{
    if(!await confirmAction({title:session.current?'退出当前登录会话？':'退出这个登录会话？',message:`${session.device} · ${session.last_ip||session.ip||'未知 IP'}。旧访问与刷新凭证会在后续请求中被拒绝。`,label:'确认退出',danger:true}))return
    const {data}=await api.post(`/user/security/sessions/${session.id}/revoke`,{reason:'用户在账号安全页退出会话'})
    if(data.current_ended)endSession({message:'你已退出当前会话',event:{reason:'self_revoke',at:new Date().toISOString()}})
    else{toast('会话已退出','success');await load()}
  }catch(e){toast(errorText(e,'会话退出失败'),'error')}
  finally{busy.value=''}
}
async function logoutAll(){
  if(loading.value||saving.value||busy.value||!loaded.value)return
  busy.value='all'
  try{
    if(!await confirmAction({title:'退出所有登录会话？',message:'包含当前会话。所有设备需要重新登录，操作将写入安全审计。',label:'确认全部退出',danger:true}))return
    await api.delete('/user/sessions');endSession({message:'你已退出所有登录会话',event:{reason:'self_revoke',at:new Date().toISOString()}})
  }catch(e){error.value=errorText(e,'全部退出失败')}
  finally{busy.value=''}
}
onMounted(load);onBeforeUnmount(()=>{disposed=true;controller?.abort()})
</script>
<style scoped src="../assets/security-sessions.css"></style>
