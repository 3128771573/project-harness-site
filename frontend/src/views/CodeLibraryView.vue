<template><main id="main-content" class="code-page">
 <header class="code-page-head"><div><h1>代码库</h1><p>浏览公开源码，复制、下载，跟着步骤在本地运行。</p></div><span class="code-count">{{items.length}} 份公开内容</span></header>
 <p v-if="error" role="alert" class="code-notice">{{error}} <button @click="load">重新加载</button></p>
 <div class="code-catalog"><aside class="code-category"><h2>分类</h2><button :class="{active:!category}" @click="category=''">全部公开</button><button v-for="c in categories" :key="c" :class="{active:category===c}" @click="category=c">{{c}}</button></aside>
 <section><div class="code-filters"><input v-model="q" type="search" aria-label="搜索公开代码" placeholder="搜索标题、标签或系列…"><select v-model="language" aria-label="编程语言"><option value="">所有语言</option><option v-for="l in languages" :key="l">{{l}}</option></select><select v-model="platform" aria-label="开发平台"><option value="">所有平台</option><option v-for="p in platforms" :key="p">{{p}}</option></select><select v-model="tag" aria-label="标签"><option value="">所有标签</option><option v-for="t in tags" :key="t">{{t}}</option></select><select v-model="sort" aria-label="排序"><option value="new">最近更新</option><option value="title">标题排序</option><option value="series">系列顺序</option></select></div>
  <p v-if="loading" class="code-empty">正在加载代码库…</p><p v-else-if="!filtered.length" class="code-empty">{{items.length?'没有符合筛选条件的内容。':'暂时没有公开代码，发布后会在这里展示。'}}</p>
  <div class="code-cards"><router-link v-for="item in visible" :key="item.id" :to="`/code/${item.slug}`" class="code-card"><div class="code-card-meta"><span>{{(item.languages||[item.language]).join(' · ')}}</span><span>v{{item.latest}}</span><span v-if="site.public_interactions_enabled && codeProjectFeatures(item.slug, item.latest).play" class="code-play-badge">可在线试玩</span></div><h2>{{item.title}}<small v-if="item.pinned">置顶</small></h2><p>{{item.summary}}</p><div class="code-tags"><span v-for="t in item.tags" :key="t">{{t}}</span></div><footer><span>{{item.category||'未分类'}}</span><span>打开代码 ↗</span></footer></router-link></div>
  <button v-if="filtered.length>limit" class="code-load" @click="limit+=18">继续显示 · 还有{{filtered.length-limit}}份</button>
 </section></div>
</main></template>
<script setup>
import {computed,onMounted,onBeforeUnmount,ref,watch} from 'vue'
import { codeProjectFeatures } from '../utils/codeProjectFeatures'
import { useSiteStore } from '../stores/site'
import {publicCode} from '../utils/codeLibrary'
const site = useSiteStore()
const items=ref([]),categories=ref([]),category=ref(''),q=ref(''),language=ref(''),platform=ref(''),tag=ref(''),sort=ref('new'),error=ref(''),loading=ref(true),limit=ref(18)
const controller=new AbortController()
const languages=computed(()=>[...new Set(items.value.flatMap(x=>x.languages||[x.language]))].sort()),tags=computed(()=>[...new Set(items.value.flatMap(x=>x.tags||[]))].sort())
const platforms=computed(()=>[...new Set(items.value.flatMap(x=>x.platforms||[]))].sort())
const filtered=computed(()=>items.value.filter(x=>(!category.value||x.category===category.value||x.category.startsWith(category.value+'/'))&&(!language.value||(x.languages||[x.language]).includes(language.value))&&(!platform.value||x.platforms?.includes(platform.value))&&(!tag.value||x.tags?.includes(tag.value))&&[x.title,x.summary,x.series,x.target||'',...x.languages||[],...x.platforms||[],...x.tags||[]].join(' ').toLowerCase().includes(q.value.toLowerCase())).sort((a,b)=>Number(b.pinned)-Number(a.pinned)||a.sort_order-b.sort_order||(sort.value==='title'?a.title.localeCompare(b.title):sort.value==='series'?a.series.localeCompare(b.series)||a.series_order-b.series_order:String(b.updated_at).localeCompare(a.updated_at))))
const visible=computed(()=>filtered.value.slice(0,limit.value));watch([q,category,language,platform,tag,sort],()=>limit.value=18)
async function load(){loading.value=true;error.value='';try{const data=await publicCode('/catalog',{signal:controller.signal});items.value=data.items;categories.value=data.categories}catch(e){if(!controller.signal.aborted)error.value=e.message}finally{loading.value=false}}
onMounted(load);onBeforeUnmount(()=>controller.abort())
</script>
<style src="../assets/code-library.css"></style>
