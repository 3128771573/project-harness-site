<template><SessionSecurityNotice v-if="sessionNotice" :key="`${sessionNotice.kind}-${sessionNotice.event?.at || sessionNotice.risk?.login?.time || ''}`" /></template>
<script setup>
import { defineAsyncComponent, onMounted, onBeforeUnmount, watch } from 'vue'
import { useRoute } from 'vue-router'
import { endSession, sessionNotice } from '../stores/sessionNotice'
const route=useRoute(),SessionSecurityNotice=defineAsyncComponent(()=>import('./SessionSecurityNotice.vue'))
let timer,busy=false,alive=true
function token(){try{return localStorage.getItem('harness_access')}catch{return null}}
async function check(){clearTimeout(timer);if(!alive||document.hidden||!token()||busy)return;busy=true;try{const {default:api}=await import('../api/client');if(alive&&token())await api.post('/user/security/heartbeat',null,{timeout:10000})}catch{/* The API interceptor handles ended sessions. Network failures are not security findings. */}finally{busy=false;if(alive&&!document.hidden&&token())timer=setTimeout(check,30000)}}
function presence(){clearTimeout(timer);if(!document.hidden)check()}
function storage(event){if(event.key==='harness_access'){if(!event.newValue&&event.oldValue)endSession({code:'session_ended',message:'账号已在其他标签页退出'});else presence()}}
async function ended(){clearTimeout(timer);const {useAccountStore}=await import('../stores/account');useAccountStore().clear()}
watch(()=>route.path,()=>{if(!timer&&!busy&&token())check()})
onMounted(()=>{check();document.addEventListener('visibilitychange',presence);window.addEventListener('storage',storage);window.addEventListener('harness-auth-change',presence);window.addEventListener('harness-auth-ended',ended)})
onBeforeUnmount(()=>{alive=false;clearTimeout(timer);document.removeEventListener('visibilitychange',presence);window.removeEventListener('storage',storage);window.removeEventListener('harness-auth-change',presence);window.removeEventListener('harness-auth-ended',ended)})
</script>
