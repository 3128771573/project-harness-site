<template>
  <p ref="root" class="home-typed-line" :data-phase="phase" :data-running="running">
    <span class="typed-accessible">{{ phrases[0] }}</span><span aria-hidden="true" class="typed-visible">{{ text }}<span class="typed-cursor" :class="{paused:!running}"/></span>
  </p>
</template>
<script setup>
import {computed,onBeforeUnmount,onMounted,ref} from 'vue'
const phrases=['记录灵感，也记录实现它的过程。','在代码与生活之间，积攒新的发现。','把偶然的发现，变成下一次尝试。','一点好奇，一点耐心，一点新的可能。']
const root=ref(null),index=ref(0),length=ref(0),phase=ref('typing'),quiet=ref(false),visible=ref(false),hidden=ref(false)
const text=computed(()=>Array.from(phrases[index.value]).slice(0,length.value).join(''))
const running=computed(()=>!quiet.value&&visible.value&&!hidden.value)
let timer=null,observer,media,deadline=0,remaining=300,disposed=false
function pause(){if(timer!==null){remaining=Math.max(0,deadline-performance.now());clearTimeout(timer);timer=null}}
function schedule(delay=remaining){if(disposed||timer!==null||!running.value)return;remaining=delay;deadline=performance.now()+delay;timer=setTimeout(step,delay)}
function step(){
  timer=null;if(disposed||!running.value)return
  const size=Array.from(phrases[index.value]).length
  if(phase.value==='typing'){length.value++;if(length.value>=size){phase.value='holding';schedule(2300)}else schedule(105)}
  else if(phase.value==='holding'){phase.value='deleting';schedule(55)}
  else if(phase.value==='deleting'){length.value=Math.max(0,length.value-1);if(!length.value){phase.value='gap';schedule(380)}else schedule(55)}
  else{index.value=(index.value+1)%phrases.length;phase.value='typing';schedule(105)}
}
function motion(){pause();quiet.value=media.matches;index.value=0;length.value=quiet.value?Array.from(phrases[0]).length:0;phase.value=quiet.value?'static':'typing';remaining=300;schedule()}
function visibility(){hidden.value=document.hidden;if(hidden.value)pause();else schedule()}
onMounted(()=>{
  media=matchMedia('(prefers-reduced-motion: reduce)');hidden.value=document.hidden;motion()
  if('IntersectionObserver' in window){observer=new IntersectionObserver(([entry])=>{visible.value=entry.isIntersecting;if(visible.value)schedule();else pause()});observer.observe(root.value)}else{visible.value=true;schedule()}
  if(media.addEventListener)media.addEventListener('change',motion);else media.addListener(motion)
  document.addEventListener('visibilitychange',visibility)
})
onBeforeUnmount(()=>{disposed=true;pause();observer?.disconnect();if(media?.removeEventListener)media.removeEventListener('change',motion);else media?.removeListener(motion);document.removeEventListener('visibilitychange',visibility)})
</script>
<style scoped>
.home-typed-line{height:3.4em;max-width:100%;margin:27px 0 0;color:var(--lab-muted);font-size:clamp(16px,2.1vw,25px);line-height:1.7;letter-spacing:.03em;text-wrap:balance}
.typed-visible{overflow-wrap:anywhere}.typed-cursor{display:inline-block;width:2px;height:1em;margin-left:5px;vertical-align:-.1em;background:var(--lab-accent);animation:typed-blink 1.1s steps(2,start) infinite}.typed-cursor.paused{animation-play-state:paused}
.typed-accessible{position:absolute;width:1px;height:1px;padding:0;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
@keyframes typed-blink{50%{opacity:0}}
@media(prefers-reduced-motion:reduce){.typed-cursor{display:none;animation:none}}
</style>
