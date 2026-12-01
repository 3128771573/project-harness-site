// Public appearance only; no persistence or device/location APIs.
let accent=''
const properties=['--primary-color','--primary-hover','--accent-color','--gradient-brand','--bg-active','--sidebar-active-text','--site-accent','--site-accent-ink']
const hex=value=>'#'+value.map(n=>Math.round(n).toString(16).padStart(2,'0')).join('')
const rgb=value=>value.slice(1).match(/../g).map(n=>parseInt(n,16))
function luminance(values){return values.map(v=>{const n=v/255;return n<=.04045?n/12.92:((n+.055)/1.055)**2.4}).reduce((sum,n,i)=>sum+n*[.2126,.7152,.0722][i],0)}
export function readableAccent(value,dark){
  let color=rgb(value),background=dark?[23,35,40]:[245,248,246],base=luminance(background)
  for(let i=0;i<40;i++){const light=luminance(color);if((Math.max(base,light)+.05)/(Math.min(base,light)+.05)>=4.7)break;color=color.map(n=>n+(dark?255-n:-n)*.08)}
  return hex(color)
}
export function backgroundPath(value){return typeof value==='string'&&/^\/uploads\/site-backgrounds\/[a-f0-9]{32}\.webp$/.test(value)?value:''}
export function refreshSiteAppearance(){
  const root=document.documentElement
  if(!accent){for(const key of properties)root.style.removeProperty(key);root.removeAttribute('data-custom-accent');return}
  const dark=root.getAttribute('data-theme')==='dark',color=readableAccent(accent,dark),ink=dark?'#07110e':'#ffffff'
  for(const key of ['--primary-color','--primary-hover','--accent-color','--site-accent'])root.style.setProperty(key,color)
  root.style.setProperty('--gradient-brand',`linear-gradient(135deg,${color},${color})`);root.style.setProperty('--bg-active',`color-mix(in srgb,${color} 12%,transparent)`)
  root.style.setProperty('--site-accent-ink',ink);root.style.setProperty('--sidebar-active-text',ink);root.setAttribute('data-custom-accent','')
}
export function setSiteAppearance(value){accent=typeof value==='string'&&/^#[a-f0-9]{6}$/i.test(value)?value:'';refreshSiteAppearance()}
