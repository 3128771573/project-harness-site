<template>
  <slot v-if="exempt || (!loading && !state?.blocked && (!failure || state !== null))" />
  <MaintenanceScreen v-else-if="state?.blocked" :state="state" :checking="checking" @retry="check" />
  <main v-else class="availability-wait" aria-live="polite"><h1>{{ failure ? '暂时无法连接网站' : '正在连接网站' }}</h1><p>{{ failure ? '无法获取访问状态。请重新连接，或查看运行状态。' : '正在检查网站是否可访问。' }}</p><div v-if="failure"><button @click="check">重新连接</button><a href="https://status.platformharness.ltd/">查看运行状态 ↗</a></div></main>
</template>
<script setup>
import { computed, defineAsyncComponent, onMounted, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { entryJson } from '../utils/entryRequests'
const MaintenanceScreen=defineAsyncComponent(()=>import('./MaintenanceScreen.vue'))
const route=useRoute(),state=ref(null),loading=ref(true),checking=ref(false),failure=ref(false)
const exempt=computed(()=>['/login','/privacy','/docs','/status','/account/security'].includes(route.path)||(route.path.startsWith('/admin')||route.path.startsWith('/records'))||(route.path==='/settings'&&route.query.tab==='security'))
let controller,timer,generation=0,disposed=false
function token(){try{return localStorage.getItem('harness_access')}catch{return null}}
function identity(){try{if(!token())return 'anonymous';const user=JSON.parse(localStorage.getItem('harness_user')||'null');return user?.uid?`${user.uid}:${user.role}`:token()}catch{return 'anonymous'}}
let lastIdentity=identity()
async function check(){
 clearTimeout(timer);controller?.abort();controller=new AbortController();const current=controller,turn=++generation
 checking.value=true;const timeout=setTimeout(()=>current.abort(),8000)
 try{const access=token();const data=await entryJson('/api/v1/system/availability',{headers:access?{Authorization:`Bearer ${access}`}:{},cache:'no-store',signal:current.signal});if(turn!==generation||disposed)return;state.value=data;failure.value=false}
 catch{if(turn===generation&&!disposed)failure.value=true}
 finally{clearTimeout(timeout);if(turn===generation&&!disposed){checking.value=false;loading.value=false;let delay=30000;if(state.value?.next_change_at){const delta=Date.parse(state.value.next_change_at)-Date.parse(state.value.server_time);if(delta>0)delay=Math.min(delay,Math.max(1000,delta+100))}timer=setTimeout(()=>{if(!document.hidden)check();else timer=setTimeout(visible,30000)},delay)}}
}
function visible(){if(!document.hidden)check()}
function authChanged(){const current=identity();if(current!==lastIdentity){lastIdentity=current;generation++;controller?.abort();clearTimeout(timer);checking.value=false;state.value=null;loading.value=true;failure.value=false}visible()}
function storageChanged(event){if(event.key===null||['harness_access','harness_user'].includes(event.key))authChanged()}
function received(event){if(event.detail?.blocked){state.value=event.detail;loading.value=false;failure.value=false}}
watch(()=>route.fullPath,check)
onMounted(()=>{check();document.addEventListener('visibilitychange',visible);window.addEventListener('online',visible);window.addEventListener('storage',storageChanged);for(const event of ['harness-auth-change','harness-auth-ended'])window.addEventListener(event,authChanged);window.addEventListener('harness:maintenance',received)})
onBeforeUnmount(()=>{disposed=true;generation++;controller?.abort();clearTimeout(timer);document.removeEventListener('visibilitychange',visible);window.removeEventListener('online',visible);window.removeEventListener('storage',storageChanged);for(const event of ['harness-auth-change','harness-auth-ended'])window.removeEventListener(event,authChanged);window.removeEventListener('harness:maintenance',received)})
</script>
<style scoped>
.availability-wait{min-height:85dvh;display:flex;flex-direction:column;justify-content:center;align-items:center;text-align:center;padding:30px;background:var(--bg-primary);color:var(--text-primary)}.availability-wait h1{font-size:clamp(23px,4vw,36px);font-weight:500;margin:22px 0 15px}.availability-wait p{font-size:13px;color:var(--text-secondary);line-height:1.9}.availability-wait>div{display:flex;gap:24px;align-items:center;margin-top:30px;font-size:12px}.availability-wait button{border:1px solid var(--border-color);border-radius:10px;padding:12px 18px;background:var(--bg-card);color:var(--text-primary);cursor:pointer}
</style>
