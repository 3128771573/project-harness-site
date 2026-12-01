<template><section v-if="visible.length" class="home-announcements" aria-label="网站公告"><AnnouncementCard v-for="item in visible" :key="`${item.id}-${item.revision}`" :announcement="item" dismissible @dismiss="dismiss(item)" /></section></template>
<script setup>
import { computed, ref, onMounted, onBeforeUnmount } from 'vue'
import AnnouncementCard from './AnnouncementCard.vue'
const items=ref([]),hidden=ref(new Set()),clock=ref(Date.now())
let timer,controller,alive=true,serverAt=0,receivedAt=0,generation=0
const now=()=>serverAt ? serverAt+(performance.now()-receivedAt) : Date.now()
const key=item=>`harness-announcement:${item.id}:${item.revision}`
const visible=computed(()=>items.value.filter(item=>!hidden.value.has(key(item))&&(!item.ends_at||Date.parse(item.ends_at)>clock.value)))
function dismiss(item){const next=new Set(hidden.value);next.add(key(item));hidden.value=next;try{sessionStorage.setItem(key(item),'hidden')}catch{}}
async function load(){
 clearTimeout(timer);if(document.hidden||!alive)return
 const id=++generation;controller?.abort();const requestController=new AbortController();controller=requestController;const timeout=setTimeout(()=>requestController.abort(),8000)
 let nextChange=null
 try{
  const response=await fetch('/api/v1/system/announcements',{signal:controller.signal,cache:'no-store'})
  if(!response.ok)throw Error('unavailable')
  const data=await response.json();if(!alive||id!==generation)return
  if(!Array.isArray(data.items))return
  serverAt=Date.parse(data.server_time)||Date.now();receivedAt=performance.now();clock.value=now()
  items.value=data.items.slice(0,3);const next=new Set(hidden.value)
  for(const item of items.value)try{if(sessionStorage.getItem(key(item))==='hidden')next.add(key(item))}catch{}
  hidden.value=next;nextChange=Date.parse(data.next_change_at)
 }catch{/* Optional content must not block the homepage. */}
 finally{
  clearTimeout(timeout)
  if(alive&&id===generation&&!document.hidden){clock.value=now();const expires=items.value.map(i=>Date.parse(i.ends_at)).filter(t=>t>clock.value);const boundary=Math.min(nextChange||Infinity,...expires);timer=setTimeout(()=>{clock.value=now();load()},Math.max(1000,Math.min(60000,boundary-clock.value+100)))}
 }
}
function presence(){if(document.hidden){clearTimeout(timer);controller?.abort()}else load()}
onMounted(()=>{load();document.addEventListener('visibilitychange',presence)})
onBeforeUnmount(()=>{alive=false;clearTimeout(timer);controller?.abort();document.removeEventListener('visibilitychange',presence)})
</script>
<style scoped>.home-announcements{max-width:1200px;margin:0 auto;padding:24px 28px 0;display:grid;gap:12px}@media(max-width:760px){.home-announcements{padding:18px 18px 0}}</style>
