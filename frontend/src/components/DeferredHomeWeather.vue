<template>
  <div ref="host">
    <component :is="weather" v-if="weather" :location="location" :location-loading="locationLoading" @retry-location="$emit('retry-location')" />
    <section v-else class="weather-placeholder" aria-label="天气" :aria-busy="busy">
      <h2>天气</h2><p>{{ failed?'天气暂时无法加载。':'正在准备天气…' }}</p><button v-if="failed" type="button" @click="reload">重新加载页面</button>
    </section>
  </div>
</template>
<script setup>
import {onMounted,onBeforeUnmount,ref,shallowRef} from 'vue'
defineProps({location:{type:Object,default:null},locationLoading:Boolean})
defineEmits(['retry-location'])
const host=ref(null),weather=shallowRef(null),busy=ref(false),failed=ref(false)
let observer,disposed=false
function reload(){window.location.reload()}
async function load(){
  if(busy.value||weather.value||disposed)return
  busy.value=true;failed.value=false
  try{const module=await import('./HomeWeather.vue');if(!disposed)weather.value=module.default}
  catch{if(!disposed)failed.value=true}
  finally{if(!disposed)busy.value=false}
}
onMounted(()=>{
  if(!('IntersectionObserver' in window)){load();return}
  observer=new IntersectionObserver(entries=>{if(entries.some(entry=>entry.isIntersecting)){observer.disconnect();load()}},{rootMargin:'240px'})
  observer.observe(host.value)
})
onBeforeUnmount(()=>{disposed=true;observer?.disconnect()})
</script>
<style scoped>
.weather-placeholder{min-height:340px;border:1px solid var(--lab-border);border-radius:20px;background:var(--lab-card);padding:26px;color:var(--lab-muted)}.weather-placeholder h2{font-size:20px;color:var(--lab-text);margin:0 0 18px}.weather-placeholder p{font-size:13px}.weather-placeholder button{margin-top:18px;min-height:44px;padding:8px 14px;border:1px solid var(--lab-border);border-radius:9px;background:var(--lab-bg);color:var(--lab-text);font:inherit;cursor:pointer}.weather-placeholder button:focus-visible{outline:2px solid var(--lab-accent);outline-offset:3px}
</style>
