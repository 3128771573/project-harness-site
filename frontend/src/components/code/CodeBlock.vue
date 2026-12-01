<template>
 <section ref="root" class="code-reader" :class="{expanded,compact}" :style="style" @keydown.esc="escape" @keydown="shortcut">
  <header><div class="reader-file-name"><svg viewBox="0 0 16 16" fill="none" aria-hidden="true"><path d="M4 1.5h5l3 3v10H4zM9 1.5v3h3" stroke="currentColor" stroke-linejoin="round"/></svg><strong>{{path}}</strong><span v-if="!compact">{{lines.length}} 行</span></div><div class="code-tools"><div v-if="markdown" class="reader-preview-toggle"><button :class="{active:preview}" @click="preview=true">预览</button><button :class="{active:!preview}" @click="preview=false">源码</button></div><button v-if="!compact" class="reader-icon-button" aria-label="查找代码" title="查找代码" @click="openSearch"><svg viewBox="0 0 20 20" fill="none" aria-hidden="true"><circle cx="8" cy="8" r="5" stroke="currentColor" stroke-width="1.5"/><path d="m12 12 5 5" stroke="currentColor" stroke-width="1.5"/></svg></button><button v-if="!compact" class="reader-icon-button" :aria-label="expanded?'退出放大':'放大代码'" :title="expanded?'退出放大':'放大代码'" @click="expand"><svg viewBox="0 0 20 20" fill="none" aria-hidden="true"><path d="M7 3H3v4m10-4h4v4M3 13v4h4m10-4v4h-4" stroke="currentColor" stroke-width="1.5"/></svg></button><button class="reader-copy" :class="{copied}" @click="copy"><svg viewBox="0 0 18 18" fill="none" aria-hidden="true"><path v-if="copied" d="m4 9 3 3 7-7" stroke="currentColor" stroke-width="1.5"/><path v-else d="M6 6h9v9H6zM3 11H2V2h9v1" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round"/></svg>{{copied?'已复制':'复制代码'}}</button></div></header>
  <div v-if="searchOpen" class="code-find"><label><input ref="searchBox" v-model="find" type="search" placeholder="查找代码…" aria-label="搜索代码" maxlength="100"></label><span>{{find?`${matches.length} 处匹配`:''}}</span><button v-if="matches.length" aria-label="下一个匹配" @click="nextMatch">↓</button><button aria-label="关闭查找" @click="searchOpen=false;find=''">×</button></div>
  <div v-if="preview&&markdown" class="code-document"><CodeMarkdown :text="code"/></div>
  <pre v-else ref="viewport" :class="{wrap:prefs.wrap}" @scroll.passive="onScroll"><code><span v-if="virtual&&start" class="reader-spacer" aria-hidden="true" :style="{height:start*rowHeight+'px'}"/><span v-for="line in rendered" :id="`${blockId}-${line.number}`" :key="line.number" class="code-line" :class="{matched:find&&line.text.toLowerCase().includes(find.toLowerCase())}"><a :href="`#L${line.number}`" :aria-label="`第${line.number}行`" @click.prevent="anchor(line.number)">{{line.number}}</a><span v-html="line.html||' '"/></span><span v-if="virtual&&end<lines.length" class="reader-spacer" aria-hidden="true" :style="{height:(lines.length-end)*rowHeight+'px'}"/></code><button v-if="prefs.wrap&&lines.length>wrapLimit" class="reader-more" @click="wrapLimit+=400">继续显示后续行（复制始终包含完整文件）</button></pre>
  <span class="reader-status" role="status">{{message}}</span>
 </section>
</template>
<script setup>
import {computed,ref,useId,watch,onMounted,onBeforeUnmount,nextTick} from 'vue'
import {copyText,highlight} from '../../utils/codeLibrary'
import {useCodeReaderPrefs} from '../../utils/codeReaderPrefs'
import CodeMarkdown from './CodeMarkdown.vue'
const props=defineProps({code:{type:String,default:''},path:{type:String,default:'代码'},compact:Boolean}),emit=defineEmits(['copied','line'])
const {prefs,style}=useCodeReaderPrefs(),root=ref(null),viewport=ref(null),searchBox=ref(null),find=ref(''),searchOpen=ref(false),expanded=ref(false),copied=ref(false),message=ref(''),preview=ref(false),scrollTop=ref(0),height=ref(600),wrapLimit=ref(400),blockId=useId()
const markdown=computed(()=>/\.md$/i.test(props.path)),lines=computed(()=>props.code.split('\n')),rowHeight=computed(()=>prefs.size*1.8),virtual=computed(()=>!prefs.wrap&&lines.value.length>400),start=computed(()=>virtual.value?Math.max(0,Math.floor(scrollTop.value/rowHeight.value)-12):0),end=computed(()=>virtual.value?Math.min(lines.value.length,start.value+Math.ceil(height.value/rowHeight.value)+28):prefs.wrap?Math.min(lines.value.length,wrapLimit.value):lines.value.length)
const cache=new Map(),positions=new Map()
const rendered=computed(()=>lines.value.slice(start.value,end.value).map((text,i)=>{const number=start.value+i+1;if(!cache.has(number))cache.set(number,highlight(text));return {number,text,html:cache.get(number)}}))
const matches=computed(()=>find.value?lines.value.flatMap((l,i)=>l.toLowerCase().includes(find.value.toLowerCase())?[i+1]:[]):[])
let resize,frame,copyTimer,matchIndex=0
watch(()=>props.code,()=>{cache.clear();copied.value=false;message.value='';find.value='';wrapLimit.value=400})
watch(()=>props.path,async (value,old)=>{if(viewport.value&&old)positions.set(old,{top:viewport.value.scrollTop,left:viewport.value.scrollLeft});preview.value=/\.md$/i.test(value);scrollTop.value=0;await nextTick();const p=positions.get(value);if(viewport.value){viewport.value.scrollTop=p?.top||0;viewport.value.scrollLeft=p?.left||0;scrollTop.value=viewport.value.scrollTop}measure()},{immediate:true})
watch(find,()=>matchIndex=0)
watch(()=>prefs.wrap,()=>{scrollTop.value=0;if(viewport.value)viewport.value.scrollTop=0})
function measure(){height.value=viewport.value?.clientHeight||600}
function onScroll(){if(frame)return;frame=requestAnimationFrame(()=>{frame=null;scrollTop.value=viewport.value?.scrollTop||0;measure()})}
async function openSearch(){preview.value=false;searchOpen.value=true;await nextTick();searchBox.value?.focus();measure()}
function shortcut(e){if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='f'){e.preventDefault();openSearch()}}
async function jump(n){if(!n)return;preview.value=false;if(prefs.wrap)wrapLimit.value=Math.max(wrapLimit.value,n);await nextTick();if(virtual.value&&viewport.value){viewport.value.scrollTop=(n-1)*rowHeight.value;scrollTop.value=viewport.value.scrollTop;return}const line=document.getElementById(`${blockId}-${n}`);if(line&&viewport.value)viewport.value.scrollTop=Math.max(0,line.offsetTop-viewport.value.offsetTop-40)}
function nextMatch(){if(matches.value.length){jump(matches.value[matchIndex%matches.value.length]);matchIndex++}}
async function copy(){try{await copyText(props.code);copied.value=true;message.value='代码已复制';clearTimeout(copyTimer);copyTimer=setTimeout(()=>{copied.value=false;message.value=''},2200);emit('copied')}catch(e){message.value=e.message}}
function anchor(n){history.replaceState(history.state,'',location.pathname+location.search+'#L'+n);emit('line',n)}
function expand(){expanded.value=!expanded.value;nextTick(measure)}
function escape(){if(expanded.value)expanded.value=false;else if(searchOpen.value){searchOpen.value=false;find.value=''}}
onMounted(async()=>{await nextTick();measure();resize=new ResizeObserver(measure);if(root.value)resize.observe(root.value);const match=/^#L(\d+)$/.exec(location.hash);if(match&&Number(match[1])<=lines.value.length)jump(Number(match[1]))})
onBeforeUnmount(()=>{resize?.disconnect();clearTimeout(copyTimer);if(frame)cancelAnimationFrame(frame)})
</script>
