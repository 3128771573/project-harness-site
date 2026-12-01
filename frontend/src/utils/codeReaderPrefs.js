import {computed,reactive,watch} from 'vue'
import {useThemeStore} from '../stores/theme'
const key='harness-code-reader',defaults={palette:'auto',background:'#1e1e1e',font:'cascadia',size:14,wrap:false}
const fonts={cascadia:'"Cascadia Code", "Cascadia Mono", Consolas, "Microsoft YaHei", monospace',consolas:'Consolas, "SFMono-Regular", "Liberation Mono", "Microsoft YaHei", monospace',system:'ui-monospace, "SFMono-Regular", Menlo, Consolas, "Microsoft YaHei", monospace'}
let saved={};try{saved=JSON.parse(localStorage.getItem(key)||'{}')||{}}catch{}
const prefs=reactive({palette:['auto','graphite','github','paper','custom'].includes(saved.palette)?saved.palette:defaults.palette,background:/^#[\da-f]{6}$/i.test(saved.background||'')?saved.background:defaults.background,font:Object.hasOwn(fonts,saved.font)?saved.font:defaults.font,size:Number.isFinite(Number(saved.size))?Math.min(19,Math.max(12,Number(saved.size))):defaults.size,wrap:saved.wrap===true})
watch(prefs,()=>{try{localStorage.setItem(key,JSON.stringify(prefs))}catch{}},{deep:true})
const dark={bg:'#1e1e1e',panel:'#252526',text:'#d4d4d4',muted:'#858585',border:'#353535',selection:'#264f78',keyword:'#c586c0',string:'#ce9178',number:'#b5cea8',directive:'#569cd6',comment:'#7d9b70'}
const light={bg:'#ffffff',panel:'#f6f8fa',text:'#24292f',muted:'#6e7781',border:'#d0d7de',selection:'#ddf4ff',keyword:'#cf222e',string:'#0a3069',number:'#0550ae',directive:'#8250df',comment:'#6e7781'}
function rgb(hex){return [1,3,5].map(i=>parseInt(hex.slice(i,i+2),16))}
function luminance(hex){return rgb(hex).map(v=>{v/=255;return v<=.04045?v/12.92:((v+.055)/1.055)**2.4}).reduce((sum,v,i)=>sum+v*[.2126,.7152,.0722][i],0)}
function readable(color,bg,foreground){const background=luminance(bg),target=rgb(foreground),source=rgb(color);for(let i=0;i<=10;i++){const hex='#'+source.map((v,j)=>Math.round(v+(target[j]-v)*i/10).toString(16).padStart(2,'0')).join('');const l=luminance(hex);if((Math.max(l,background)+.05)/(Math.min(l,background)+.05)>=4.5)return hex}return foreground}
export function useCodeReaderPrefs(){
 const theme=useThemeStore()
 const colors=computed(()=>{
  if(prefs.palette==='paper')return {...light,bg:'#faf7ef',panel:'#f2eee3',text:'#383b35',border:'#ded9cb',selection:'#e8edd7',keyword:'#94623b',string:'#496b46'}
  if(prefs.palette==='custom'){const hex=/^#[\da-f]{6}$/i.test(prefs.background)?prefs.background:defaults.background,isDark=luminance(hex)<.179,foreground=isDark?'#ffffff':'#000000',result={...(isDark?dark:light),bg:hex,text:foreground};for(const key of ['muted','keyword','string','number','directive','comment'])result[key]=readable(result[key],hex,foreground);return result}
  return prefs.palette==='graphite'||(prefs.palette==='auto'&&theme.effectiveTheme==='dark')?dark:light
 })
 const style=computed(()=>{const value={};for(const [k,v] of Object.entries(colors.value))value['--reader-'+k]=v;value['--reader-font']=fonts[prefs.font]||fonts.cascadia;value['--reader-size']=prefs.size+'px';value['--reader-row']=prefs.size*1.8+'px';return value})
 function reset(){Object.assign(prefs,defaults)}
 return {prefs,style,reset}
}
