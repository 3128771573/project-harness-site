<template><canvas ref="canvas" class="home-particles" :data-state="state" aria-hidden="true"></canvas></template>
<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
const props = defineProps({ enabled:{type:Boolean,default:true}, dark:{type:Boolean,default:true}, paused:Boolean })
const canvas = ref(null), state = ref('paused')
const reduced = window.matchMedia('(prefers-reduced-motion: reduce)'), mobile = window.matchMedia('(max-width: 650px), (pointer: coarse)')
const connection = navigator.connection || navigator.mozConnection || navigator.webkitConnection
let context, host, observer, resizeObserver, frame = 0, resizeFrame = 0, width = 0, height = 0, last = 0, nextDraw = 0, visible = false, disposed = false, points = [], pulses = []
let documentLeft = 0, documentTop = 0, pixelRatio = 0, density = ''
const pointer = { x:0,y:0,clientX:0,clientY:0,active:false }
function constrained() { return Boolean(connection?.saveData || navigator.hardwareConcurrency && navigator.hardwareConcurrency <= 2 || navigator.deviceMemory && navigator.deviceMemory <= 2) }
function stop() { cancelAnimationFrame(frame); frame = 0; last = 0; nextDraw = 0 }
function cacheBounds(bounds = host?.getBoundingClientRect()) { if(bounds) { documentLeft=bounds.left+window.scrollX; documentTop=bounds.top+window.scrollY } }
function updatePointer() { pointer.x=pointer.clientX+window.scrollX-documentLeft; pointer.y=pointer.clientY+window.scrollY-documentTop }
function seed() {
  let value = 1739
  const random = () => { value = (value*1664525+1013904223)>>>0; return value/4294967296 }
  const count = mobile.matches ? constrained() ? 12 : 16 : constrained() ? 26 : Math.max(30,Math.min(58,Math.floor(width*height/14000)))
  points = Array.from({length:count},(_,i)=>({x:random()*width,y:random()*height,vx:(random()-.5)*15,vy:(random()-.5)*13,r:.6+random()*1.1,alpha:.3+random()*.48,bright:i%8===0}))
  pulses = []
}
function draw(dt = 0) {
  if(!context || !width || !height) return
  context.clearRect(0,0,width,height)
  if(!props.enabled) return
  const rgb = props.dark ? '0,239,190' : '8,126,97'
  for(const point of points) {
    if(dt) {
      point.x += point.vx*dt; point.y += point.vy*dt
      if(pointer.active && !mobile.matches) { const dx=point.x-pointer.x,dy=point.y-pointer.y,squaredDistance=dx*dx+dy*dy; if(squaredDistance<11025&&squaredDistance>0) { const distance=Math.sqrt(squaredDistance),force=(1-distance/105)*35*dt; point.x+=dx/distance*force; point.y+=dy/distance*force } }
      if(point.x < -8) point.x=width+8; if(point.x>width+8) point.x=-8
      if(point.y < -8) point.y=height+8; if(point.y>height+8) point.y=-8
    }
    if(point.bright) { context.beginPath(); context.arc(point.x,point.y,point.r*3.8,0,Math.PI*2); context.fillStyle=`rgba(${rgb},.055)`; context.fill() }
    context.beginPath(); context.arc(point.x,point.y,point.r,0,Math.PI*2); context.fillStyle=`rgba(${rgb},${point.alpha})`; context.fill()
  }
  if(!mobile.matches) for(let i=0;i<points.length;i++) for(let j=i+1;j<points.length;j++) { const a=points[i],b=points[j],dx=a.x-b.x,dy=a.y-b.y,squaredDistance=dx*dx+dy*dy; if(squaredDistance<13225) { const distance=Math.sqrt(squaredDistance); context.beginPath(); context.moveTo(a.x,a.y); context.lineTo(b.x,b.y); context.strokeStyle=`rgba(${rgb},${(1-distance/115)*.14})`; context.lineWidth=.65; context.stroke() } }
  pulses = pulses.filter(p=>p.life<1)
  for(const pulse of pulses) { pulse.life += dt/1.1; context.beginPath(); context.arc(pulse.x,pulse.y,8+pulse.life*85,0,Math.PI*2); context.strokeStyle=`rgba(${rgb},${Math.max(0,(1-pulse.life)*.28)})`; context.lineWidth=.8; context.stroke() }
}
function tick(now) {
  frame=0
  if(disposed) return
  if(!props.enabled || reduced.matches || !visible || document.hidden || props.paused) { sync(); return }
  const interval=1000/(mobile.matches||constrained()?24:30)
  if(!last) { draw(); last=now; nextDraw=now+interval }
  else if(now+.25>=nextDraw) { draw(Math.min((now-last)/1000,.06)); last=now; nextDraw+=interval*Math.max(1,Math.floor((now-nextDraw)/interval)+1) }
  frame=requestAnimationFrame(tick)
}
function sync() {
  stop()
  if(disposed) return
  if(!context) return
  if(!props.enabled) { draw(); state.value='off'; return }
  if(reduced.matches) { leave(); draw(); state.value='static'; return }
  if(!visible || document.hidden || props.paused) { leave(); state.value='paused'; return }
  state.value='running'; frame=requestAnimationFrame(tick)
}
function resize() {
  resizeFrame=0
  if(disposed || !canvas.value || !context || !host) return
  const bounds=host.getBoundingClientRect(),dpr=Math.min(window.devicePixelRatio||1,constrained()?1.25:1.5),nextDensity=`${mobile.matches}:${constrained()}`
  cacheBounds(bounds)
  // ResizeObserver and the viewport can report the same resize; preserve the canvas in that case.
  if(width===bounds.width&&height===bounds.height&&pixelRatio===dpr&&density===nextDensity) return
  width=bounds.width; height=bounds.height; pixelRatio=dpr; density=nextDensity
  canvas.value.width=Math.round(width*dpr); canvas.value.height=Math.round(height*dpr)
  context.setTransform(dpr,0,0,dpr,0,0); seed(); draw(); sync()
}
function scheduleResize() { if(!disposed&&!resizeFrame) resizeFrame=requestAnimationFrame(resize) }
function enter() { if(!disposed&&host) cacheBounds() }
function move(event) { if(event.pointerType!=='mouse'||mobile.matches||reduced.matches||!props.enabled||props.paused||document.hidden||!visible) return; pointer.clientX=event.clientX; pointer.clientY=event.clientY; pointer.active=true; updatePointer() }
function scroll() { if(pointer.active) updatePointer() }
function leave() { pointer.active=false }
function pulse(event) { if(reduced.matches||!props.enabled||props.paused||document.hidden||!visible||event.target.closest('a,button,input,select,textarea,label,[role="button"]')) return; pulses.push({x:event.clientX+window.scrollX-documentLeft,y:event.clientY+window.scrollY-documentTop,life:0}); pulses=pulses.slice(-3); if(event.pointerType!=='mouse') leave() }
watch(()=>[props.enabled,props.dark,props.paused],()=>{ pulses=[]; sync(); if(state.value==='paused') draw() })
onMounted(()=>{
  context=canvas.value?.getContext('2d'); host=canvas.value?.parentElement
  if(!context||!host) { state.value='off'; return }
  resizeObserver=new ResizeObserver(scheduleResize); resizeObserver.observe(host)
  observer=new IntersectionObserver(entries=>{ visible=entries[0].isIntersecting&&entries[0].intersectionRatio>.02; sync() },{threshold:[0,.02],rootMargin:'-120px 0px 0px 0px'}); observer.observe(host)
  host.addEventListener('pointerenter',enter,{passive:true}); host.addEventListener('pointermove',move,{passive:true}); host.addEventListener('pointerleave',leave,{passive:true}); host.addEventListener('pointerup',pulse,{passive:true})
  document.addEventListener('visibilitychange',sync); window.addEventListener('resize',scheduleResize,{passive:true}); window.addEventListener('scroll',scroll,{passive:true}); reduced.addEventListener('change',sync); mobile.addEventListener('change',scheduleResize); connection?.addEventListener?.('change',scheduleResize)
  resize()
})
onBeforeUnmount(()=>{ disposed=true; stop(); cancelAnimationFrame(resizeFrame); observer?.disconnect(); resizeObserver?.disconnect(); host?.removeEventListener('pointerenter',enter); host?.removeEventListener('pointermove',move); host?.removeEventListener('pointerleave',leave); host?.removeEventListener('pointerup',pulse); document.removeEventListener('visibilitychange',sync); window.removeEventListener('resize',scheduleResize); window.removeEventListener('scroll',scroll); reduced.removeEventListener('change',sync); mobile.removeEventListener('change',scheduleResize); connection?.removeEventListener?.('change',scheduleResize) })
</script>
<style scoped>
.home-particles { position:absolute; inset:0; width:100%; height:100%; z-index:-1; pointer-events:none; opacity:.85; mask-image:linear-gradient(#000 75%,transparent); }
</style>
