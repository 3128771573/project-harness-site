import { onBeforeUnmount, onMounted } from 'vue'

/** Pointer events only update coordinates; animation work stops once the light settles. */
export function useHomeSpotlight(element) {
  const motion = window.matchMedia('(prefers-reduced-motion: reduce)')
  const pointer = window.matchMedia('(hover: hover) and (pointer: fine)')
  const connection = navigator.connection || navigator.mozConnection || navigator.webkitConnection
  let root, surface, observer, resizeObserver, frame = 0, last = 0
  let x = 0, y = 0, targetX = 0, targetY = 0, clientX = 0, clientY = 0, documentLeft = 0, documentTop = 0
  let initialized = false, visible = true, disposed = false
  function allowed() { return !disposed && !document.hidden && visible && !motion.matches && pointer.matches && !connection?.saveData }
  function stop() { cancelAnimationFrame(frame); frame = 0; last = 0 }
  function cacheBounds() {
    if(!root) return
    const bounds = root.getBoundingClientRect()
    documentLeft = bounds.left + window.scrollX; documentTop = bounds.top + window.scrollY
  }
  function updateTarget() { targetX = clientX + window.scrollX - documentLeft; targetY = clientY + window.scrollY - documentTop }
  function paint(now) {
    frame = 0
    if(!surface || !allowed()) return
    // Keep the same trailing speed on 60 Hz and 120 Hz displays.
    const elapsed = last ? Math.min(now-last,50) : 1000/60
    const blend = 1-Math.pow(.84,elapsed/(1000/60))
    last = now; x += (targetX-x)*blend; y += (targetY-y)*blend
    surface.style.setProperty('--spot-x',x.toFixed(2)+'px'); surface.style.setProperty('--spot-y',y.toFixed(2)+'px')
    if(Math.abs(targetX-x)+Math.abs(targetY-y) > .5) frame = requestAnimationFrame(paint)
    else last = 0
  }
  function move(event) {
    if(!root || !allowed() || event.pointerType !== 'mouse') return
    clientX = event.clientX; clientY = event.clientY; updateTarget()
    if(!initialized) { x = targetX; y = targetY; initialized = true; root.style.setProperty('--spot-opacity','1') }
    if(!frame) frame = requestAnimationFrame(paint)
  }
  function leave() { stop(); root?.style.setProperty('--spot-opacity','0'); initialized = false }
  function scroll() { if(!initialized || !allowed()) return; updateTarget(); if(!frame) frame = requestAnimationFrame(paint) }
  function visibility() { if(document.hidden) leave() }
  onMounted(() => {
    root = element.value; surface = root?.querySelector('.hero-spotlight') || root
    if(!root) return
    cacheBounds()
    resizeObserver = new ResizeObserver(cacheBounds); resizeObserver.observe(root)
    observer = new IntersectionObserver(entries => { visible = entries[0].isIntersecting; if(!visible) leave() }); observer.observe(root)
    root.addEventListener('pointerenter',cacheBounds,{passive:true}); root.addEventListener('pointermove',move,{passive:true}); root.addEventListener('pointerleave',leave,{passive:true})
    document.addEventListener('visibilitychange',visibility); window.addEventListener('scroll',scroll,{passive:true}); window.addEventListener('resize',cacheBounds,{passive:true})
    motion.addEventListener('change',leave); pointer.addEventListener('change',leave); connection?.addEventListener?.('change',leave)
  })
  onBeforeUnmount(() => {
    disposed = true; leave(); observer?.disconnect(); resizeObserver?.disconnect()
    root?.removeEventListener('pointerenter',cacheBounds); root?.removeEventListener('pointermove',move); root?.removeEventListener('pointerleave',leave)
    document.removeEventListener('visibilitychange',visibility); window.removeEventListener('scroll',scroll); window.removeEventListener('resize',cacheBounds)
    motion.removeEventListener('change',leave); pointer.removeEventListener('change',leave); connection?.removeEventListener?.('change',leave)
    root = null; surface = null
  })
}
