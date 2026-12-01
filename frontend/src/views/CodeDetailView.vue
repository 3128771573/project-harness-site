<template>
<main id="main-content" class="code-page code-detail" :class="{'quick-reader':quick}">
 <div v-if="loading&&!data" class="reader-initial" role="status"><span/>正在打开代码…</div>
 <section v-else-if="!data&&error" class="reader-error" role="alert"><h1>暂时无法打开</h1><p>{{error}}</p><button @click="load">重新加载</button><router-link to="/code">浏览公开代码</router-link></section>
 <template v-if="data">
  <header class="repo-heading"><div class="repo-location"><router-link to="/code">代码库</router-link><span>/</span><span>{{data.category||data.slug}}</span><span class="repo-language">{{(data.languages||[data.language]).join(' · ')}}</span></div><h1>{{data.title}}</h1><p v-if="data.summary" class="repo-summary">{{data.summary}}</p><div v-if="!quick" class="code-tags"><span v-for="t in data.tags" :key="t">{{t}}</span><span v-if="data.series">{{data.series}} · {{data.series_order}}</span></div></header>
  <div class="repo-toolbar"><div class="repo-mode"><button :class="{active:quick}" :aria-pressed="quick" @click="mode('quick')">简洁阅读</button><button :class="{active:!quick}" :aria-pressed="!quick" @click="mode('full')">完整项目</button></div><div class="repo-toolbar-actions"><a v-if="playUrl" class="repo-play" :href="playUrl">在线试玩 <span aria-hidden="true">↗</span></a><CodeAppearance/><button @click="showRun">如何运行 <span aria-hidden="true">↓</span></button><a class="repo-download" :href="download()">下载项目 <span aria-hidden="true">↓</span></a></div></div>
  <p v-if="error" role="alert" class="code-notice">{{error}}，当前仍显示 v{{data.version}}。<button @click="load">重试</button></p>
  <div class="repo-version"><span><i aria-hidden="true"/>{{data.files.length}} 个文件</span><label><select :value="data.version" aria-label="发布版本" :disabled="loading" @change="version($event.target.value)"><option v-for="v in data.versions" :key="v.number" :value="v.number">v{{v.number}}{{v.number===data.latest?' · 最新版':''}}</option></select></label><span v-if="data.version!==data.latest" class="repo-history">历史版本</span><span v-if="loading" class="repo-pending" role="status">正在读取版本…</span></div>
  <div class="code-workspace" :class="{quick}">
   <aside v-if="!quick" class="code-files"><header><strong>文件</strong><span>{{data.files.length}}</span></header><input v-model="fileSearch" type="search" placeholder="查找文件…" aria-label="查找项目文件"><div class="repo-tree"><button v-for="item in tree" :key="item.path" :class="{active:item.type==='file'&&current?.path===item.path,folder:item.type==='folder'}" :style="{'--depth':item.depth}" :aria-expanded="item.type==='folder'?!collapsed.has(item.path):undefined" @click="item.type==='folder'?toggleFolder(item.path):choose(item.path)"><span class="tree-symbol" aria-hidden="true">{{item.type==='folder'?(collapsed.has(item.path)?'›':'⌄'):'·'}}</span><span>{{item.name}}</span></button></div></aside>
   <section class="code-main">
    <div v-if="quick&&data.files.length>1" class="repo-file-tabs" role="tablist" aria-label="项目文件"><button v-for="f in data.files" :key="f.path" :class="{active:current?.path===f.path}" role="tab" :aria-selected="current?.path===f.path" @click="choose(f.path)">{{f.path}}</button></div>
    <CodeBlock v-if="current" :path="current.path" :code="current.content" @copied="event('copy')"/>
    <div class="code-file-foot"><a v-if="current" :href="download(current.path)">下载当前文件</a><span>{{data.license||''}}</span></div>
   </section>
  </div>
  <div class="repo-reading-sections"><p v-if="data.target||data.platforms?.length" class="repo-target">{{[data.target,...data.platforms||[]].filter(Boolean).join(' · ')}}</p><CodeDemo :images="data.images||[]" :videos="data.videos||[]" :expanded="!quick"/>
   <details ref="runHost" class="repo-document code-run" @toggle="runOpen=$event.target.open"><summary><span>运行指南</span><small>环境准备、命令与预期结果</small><span class="repo-disclosure" aria-hidden="true">⌄</span></summary><div v-if="runOpen" class="repo-document-body"><p v-if="!Object.values(data.guide).some(Boolean)">作者暂未填写运行步骤，请参阅项目文件。</p><template v-else><section v-if="data.guide.prerequisites"><h3>准备环境</h3><CodeMarkdown :text="data.guide.prerequisites"/></section><section v-for="key in ['hardware','build','flash']" :key="key"><template v-if="data.guide[key]"><h3>{{{hardware:'硬件与接线',build:'编译步骤',flash:'烧录与调试'}[key]}}</h3><CodeMarkdown :text="data.guide[key]"/></template></section><div v-if="hasOSCommands" class="repo-os-tabs"><button v-for="system in ['windows','macos','linux']" :key="system" :class="{active:os===system}" @click="os=system">{{system==='macos'?'macOS':system==='windows'?'Windows':'Linux'}}</button></div><section v-if="data.guide[os]"><h3>{{guideNames[os]}}</h3><p>解压项目，在项目目录中打开终端，再执行命令。</p><CodeBlock :path="`${os} 运行命令`" :code="data.guide[os]" compact @copied="event('copy')"/></section><p v-else-if="hasOSCommands">该系统的运行命令尚未填写。</p><section v-if="data.guide.expected"><h3>预期结果</h3><CodeMarkdown :text="data.guide.expected"/></section><details v-if="data.guide.troubleshooting" class="repo-troubleshooting"><summary>常见问题</summary><CodeMarkdown :text="data.guide.troubleshooting"/></details></template></div></details>
   <details v-if="data.readme&&!currentMarkdown" class="repo-document" :open="!quick" @toggle="readmeOpen=$event.target.open"><summary><span>README</span><small>项目说明</small><span class="repo-disclosure" aria-hidden="true">⌄</span></summary><div v-if="readmeOpen" class="repo-document-body"><CodeMarkdown :text="data.readme"/></div></details>
   <details v-if="!quick&&data.release_note" class="repo-document" @toggle="notesOpen=$event.target.open"><summary><span>版本说明</span><small>v{{data.version}}</small><span class="repo-disclosure" aria-hidden="true">⌄</span></summary><div v-if="notesOpen" class="repo-document-body"><CodeMarkdown :text="data.release_note"/></div></details>
  </div>
 </template>
</main>
</template>
<script setup>
import {computed,shallowRef,onBeforeUnmount,ref,watch,nextTick} from 'vue'
import {useRoute,useRouter} from 'vue-router'
import CodeDemo from '../components/code/CodeDemo.vue'
import CodeBlock from '../components/code/CodeBlock.vue'
import CodeMarkdown from '../components/code/CodeMarkdown.vue'
import CodeAppearance from '../components/code/CodeAppearance.vue'
import {publicCode,CODE_BASE,guideNames} from '../utils/codeLibrary'
import { codeProjectFeatures } from '../utils/codeProjectFeatures'
import { useSiteStore } from '../stores/site'
import {pageAnalyticsAllowed} from '../composables/usePrivacyPreferences'
const route=useRoute(),router=useRouter(),data=shallowRef(null),loading=ref(false),error=ref(''),fileSearch=ref(''),runHost=ref(null),runOpen=ref(false),readmeOpen=ref(false),notesOpen=ref(false),collapsed=ref(new Set()),os=ref(/Mac/.test(navigator.platform)?'macos':/Win/.test(navigator.platform)?'windows':'linux')
const quick=computed(()=>route.query.view!=='full'),current=computed(()=>data.value?.files.find(f=>f.path===route.query.file)||data.value?.files.find(f=>f.path===data.value.main_file)||data.value?.files[0]),currentMarkdown=computed(()=>/\.md$/i.test(current.value?.path||''))
const site = useSiteStore()
const playUrl = computed(() => site.public_interactions_enabled && !loading.value && !error.value && data.value
  ? codeProjectFeatures(data.value.slug, data.value.version).play : '')
const hasOSCommands=computed(()=>['windows','macos','linux'].some(key=>data.value?.guide?.[key]))
const tree=computed(()=>{
 if(!data.value)return []
 if(fileSearch.value)return data.value.files.filter(f=>f.path.toLowerCase().includes(fileSearch.value.toLowerCase())).map(f=>({type:'file',path:f.path,name:f.path,depth:0}))
 const root={children:new Map()}
 for(const file of data.value.files){const parts=file.path.split('/');let node=root;parts.forEach((part,i)=>{if(!node.children.has(part))node.children.set(part,{name:part,path:parts.slice(0,i+1).join('/'),type:i===parts.length-1?'file':'folder',children:new Map()});node=node.children.get(part)})}
 const result=[];function walk(node,depth){for(const child of [...node.children.values()].sort((a,b)=>Number(b.type==='folder')-Number(a.type==='folder')||a.name.localeCompare(b.name))){result.push({...child,depth});if(child.type==='folder'&&!collapsed.value.has(child.path))walk(child,depth+1)}}walk(root,0);return result
})
let controller,viewKey=''
const requestedVersion=computed(()=>Math.max(0,Math.floor(Number(route.query.v)||0)))
// A primitive key changes only for a different project/version. File, view and
// line changes reuse the already loaded immutable snapshot without a request.
const resourceKey=computed(()=>String(route.params.slug)+':'+requestedVersion.value)
function event(kind){if(!pageAnalyticsAllowed.value||!data.value)return;const payload={event_id:crypto.randomUUID(),revision:data.value.version,share:typeof route.query.share==='string'?route.query.share:'',kind};fetch(`${CODE_BASE}/entries/${data.value.slug}/events`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload),keepalive:true}).catch(()=>{})}
function countView(){if(data.value&&pageAnalyticsAllowed.value){const k=data.value.id+':'+data.value.version+':'+(route.query.share||'');if(k!==viewKey){viewKey=k;event('view')}}}
async function load(){controller?.abort();const c=controller=new AbortController(),slug=String(route.params.slug);if(data.value?.slug!==slug)data.value=null;loading.value=true;error.value='';try{const d=await publicCode('/entries/'+encodeURIComponent(slug)+'?v='+requestedVersion.value,{signal:c.signal});if(controller!==c)return;data.value=d;document.title=d.title+' · 代码库｜Harness';countView()}catch(e){if(!c.signal.aborted)error.value=e.message}finally{if(controller===c)loading.value=false}}
function mode(view){router.replace({query:{...route.query,view},hash:''})}
function version(v){router.push({query:{...route.query,v,file:undefined},hash:''})}
function choose(file){router.replace({query:{...route.query,file},hash:''})}
function toggleFolder(path){const value=new Set(collapsed.value);if(value.has(path))value.delete(path);else value.add(path);collapsed.value=value}
function download(file=''){return CODE_BASE+'/entries/'+encodeURIComponent(data.value.slug)+'/download?'+new URLSearchParams({v:data.value.version,file,share:typeof route.query.share==='string'?route.query.share:''})}
async function showRun(){event('run_click');if(runHost.value){runHost.value.open=true;runOpen.value=true;await nextTick();runHost.value.scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth',block:'start'})}}
watch(resourceKey,load,{immediate:true});watch(pageAnalyticsAllowed,countView);onBeforeUnmount(()=>controller?.abort())
watch(()=>route.fullPath,()=>{if(data.value)document.title=data.value.title+' · 代码库｜Harness'})
</script>
<style src="../assets/code-library.css"></style>
