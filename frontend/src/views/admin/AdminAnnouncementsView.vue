<template>
  <div class="announcements-admin">
    <header class="notice-page-head"><div><h1>首页公告</h1><p>编辑草稿，设置展示时间，确认后发布。</p></div><button v-if="canEdit" class="notice-button primary" :disabled="saving || opening" @click="newDraft">＋ 新建公告</button></header>
    <div class="notice-workbench">
      <section class="notice-library" aria-label="公告列表">
        <div class="notice-tabs" role="group" aria-label="公告范围"><button :aria-pressed="!archived" @click="changeArchive(false)">当前公告</button><button :aria-pressed="archived" @click="changeArchive(true)">归档箱</button></div>
        <form class="notice-search" @submit.prevent="page=1;loadRows()"><input v-model="query" aria-label="搜索公告标题" placeholder="搜索标题…" maxlength="80" /><button class="notice-button" :disabled="loading">搜索</button><button v-if="query" type="button" class="notice-clear" aria-label="清除公告搜索" @click="query='';page=1;loadRows()">×</button></form>
        <p v-if="listError" role="alert" class="notice-error">{{ listError }} <button @click="loadRows">重试</button></p>
        <p v-if="loading && !rows.length" class="notice-empty">正在读取公告…</p>
        <div v-else-if="!rows.length" class="notice-empty"><span aria-hidden="true">▤</span><h2>{{ archived ? '暂无归档公告' : query ? '没有匹配的公告' : '暂无公告' }}</h2><p>{{ archived ? '归档的公告可在这里查看并恢复为草稿。' : query ? '请修改关键词或清空搜索。' : '点击“新建公告”添加内容。' }}</p></div>
        <button v-for="row in rows" :key="row.id" class="notice-row" :class="{selected:row.id===selected?.id}" :aria-pressed="row.id===selected?.id" :disabled="saving||opening" @click="openItem(row.id)"><span class="notice-row-top"><b :class="`notice-state state-${row.state}`">{{ states[row.state] }}</b><small>{{ row.draft.pinned ? '置顶' : kinds[row.draft.kind] }}</small></span><strong>{{ row.draft.title }}</strong><span class="notice-row-summary">{{ row.draft.body }}</span><small>{{ row.has_changes ? '有尚未发布的修改' : formatTime(row.updated_at) }}</small></button>
        <div class="notice-pager"><span>{{ total }} 条公告</span><button aria-label="上一页公告" :disabled="loading||page<=1" @click="page--;loadRows()">←</button><span>{{ page }} / {{ Math.max(1,Math.ceil(total/20)) }}</span><button aria-label="下一页公告" :disabled="loading||page*20>=total" @click="page++;loadRows()">→</button></div>
      </section>
      <section v-if="editing" ref="editor" class="notice-editor" aria-label="公告编辑器">
        <header class="notice-editor-head"><div><span class="console-eyebrow">{{ selected ? `版本 ${selected.version}` : '草稿' }}</span><h2>{{ selected?.state==='archived' ? '已归档公告' : selected ? '编辑公告' : '新建公告' }}</h2></div><button class="notice-close" aria-label="关闭公告编辑器" :disabled="saving" @click="closeEditor">×</button></header>
        <p v-if="!canEdit" class="notice-info">当前账号可查看公告，编辑与发布需要超级管理员权限。</p>
        <p v-if="selected?.published" class="notice-info">{{ selected.has_changes ? '草稿与首页版本不同。发布前，访客仍会看到上次确认的内容。' : selected.state==='scheduled' ? '已安排定时生效；修改并保存草稿不会自动更新发布版本。' : '已有发布版本。编辑只会修改草稿，确认发布后才更新首页。' }}</p>
        <p v-if="saveError" class="notice-error" role="alert">{{ saveError }} <button v-if="conflict && selected" @click="openItem(selected.id,true)">重新载入最新版本</button></p>
        <form ref="formElement" class="notice-form" @submit.prevent="save">
          <fieldset :disabled="!canEdit || saving || selected?.state==='archived'">
            <label><span>公告标题 <small>{{ form.title.length }} / 80</small></span><input v-model="form.title" required maxlength="80" placeholder="例如：网站维护通知" /></label>
            <label><span>公告正文 <small>{{ form.body.length }} / 1200</small></span><textarea v-model="form.body" required maxlength="1200" rows="5" placeholder="建议简短清楚，较长内容可通过下方链接补充。支持换行，按纯文本显示。" /></label>
            <div class="notice-fields"><label><span>公告类型</span><select v-model="form.kind"><option value="notice">网站公告</option><option value="update">更新动态</option><option value="maintenance">维护通知</option></select></label><label class="notice-checkbox"><input v-model="form.pinned" type="checkbox" />置顶显示</label></div>
            <details class="notice-options"><summary>链接与定时设置 <span>{{ form.link_url || form.starts_at || form.ends_at ? '已配置' : '可选' }}</span></summary><div class="notice-options-body"><div class="notice-fields"><label><span>链接按钮文字</span><input v-model="form.link_label" maxlength="24" placeholder="例如：查看更新" /></label><label><span>链接地址</span><input v-model="form.link_url" maxlength="500" placeholder="/demo 或 https://…" /></label></div><div class="notice-fields"><label><span>生效时间（北京时间）</span><input v-model="form.starts_at" type="datetime-local" /></label><label><span>结束时间（北京时间）</span><input v-model="form.ends_at" type="datetime-local" /></label></div><p>时间可留空，发布后立即生效且不自动结束。定时消息仍需点击发布；到期自动停止展示。</p></div></details>
          </fieldset>
          <div class="notice-preview"><div><span>首页效果预览</span></div><AnnouncementCard :announcement="form" preview /><p>首页最多展示三条有效公告，置顶优先，同级按最近发布排序。隐藏仅作用于访客当前标签页；新发布版本可再次展示。</p></div>
          <footer class="notice-editor-footer"><span role="status">{{ saving ? '正在处理…' : dirty ? '有未保存的修改' : selected ? '草稿已保存' : '尚未保存' }}</span><div v-if="canEdit" class="notice-editor-buttons"><template v-if="selected?.state==='archived'"><button type="button" class="notice-button" :disabled="saving" @click="transition('restore')">恢复为草稿</button></template><template v-else><button v-if="selected?.published" type="button" class="notice-button" :disabled="saving||dirty" @click="transition('withdraw')">撤下公告</button><button type="submit" class="notice-button" :disabled="saving||(!dirty&&!!selected)">保存草稿</button><button type="button" class="notice-button primary" :disabled="saving||dirty||!selected" :title="dirty || !selected ? '请先保存草稿' : ''" @click="transition('publish')">{{ selected?.has_changes ? '发布更新' : selected?.state==='scheduled' ? '更新定时发布' : '确认发布' }}</button></template></div></footer>
          <div v-if="canEdit && selected && selected.state!=='archived'" class="notice-archive"><span>保留记录，移出当前公告。</span><button type="button" :disabled="saving||dirty" @click="transition('archive')">归档这条公告</button></div>
        </form>
      </section>
      <section v-else class="notice-welcome"><span class="notice-welcome-mark" aria-hidden="true">↗</span><h2>公告编辑</h2><p>选择公告查看或编辑，或新建一条公告。<br />草稿保存后需确认发布，才会更新首页内容。</p><button v-if="canEdit" class="notice-button primary" @click="newDraft">新建公告</button><router-link to="/" target="_blank" rel="noopener">查看网站首页 ↗</router-link></section>
    </div>
  </div>
</template>
<script setup>
import { computed, nextTick, onMounted, onBeforeUnmount, reactive, ref } from 'vue'
import { onBeforeRouteLeave, useRoute, useRouter } from 'vue-router'
import api from '../../api/client'
import { useAccountStore } from '../../stores/account'
import { confirmAction } from '../../stores/confirm'
import { errorText, toast } from '../../stores/toast'
import AnnouncementCard from '../../components/AnnouncementCard.vue'
const route=useRoute(),router=useRouter(),account=useAccountStore(),canEdit=computed(()=>account.isSuperAdmin)
const states={draft:'草稿',live:'展示中',scheduled:'待生效',expired:'已到期',archived:'已归档'},kinds={notice:'网站公告',update:'更新动态',maintenance:'维护通知'}
const blank=()=>({title:'',body:'',kind:'notice',pinned:false,link_label:'',link_url:'',starts_at:'',ends_at:''})
const rows=ref([]),total=ref(0),page=ref(1),query=ref(''),archived=ref(false),loading=ref(false),listError=ref(''),saveError=ref(''),conflict=ref(false)
const selected=ref(null),editing=ref(false),opening=ref(false),saving=ref(false),baseline=ref(''),form=reactive(blank()),editor=ref(null),formElement=ref(null)
let controller,generation=0,disposed=false
const dirty=computed(()=>editing.value&&JSON.stringify(form)!==baseline.value)
function formatTime(value){return value ? new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false}).format(new Date(/[zZ]|[+-]\d\d:\d\d$/.test(value)?value:value+'Z')) : ''}
function localTime(value){return value ? new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Shanghai',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false}).format(new Date(/[zZ]|[+-]\d\d:\d\d$/.test(value)?value:value+'Z')).replace(' ','T') : ''}
function apply(row){selected.value=row;Object.assign(form,blank(),row.draft,{starts_at:localTime(row.draft.starts_at),ends_at:localTime(row.draft.ends_at)});baseline.value=JSON.stringify(form);editing.value=true;saveError.value='';conflict.value=false}
function payload(){return {...form,starts_at:form.starts_at?new Date(form.starts_at+':00+08:00').toISOString():null,ends_at:form.ends_at?new Date(form.ends_at+':00+08:00').toISOString():null}}
async function canDiscard(){return !localStorage.getItem('harness_access') || !dirty.value || await confirmAction({title:'放弃未保存的公告修改？',message:'当前输入尚未保存；已发布内容不会受到影响。',label:'放弃修改',danger:true})}
async function reveal(){await nextTick();if(window.innerWidth<1000)editor.value?.scrollIntoView({block:'start',behavior:'instant'});editor.value?.querySelector('input')?.focus({preventScroll:true})}
async function loadRows(){const id=++generation;controller?.abort();controller=new AbortController();loading.value=true;listError.value='';try{const {data}=await api.get('/admin/announcements',{params:{page:page.value,page_size:20,q:query.value,archived:archived.value},signal:controller.signal});if(id!==generation||disposed)return;rows.value=data.items;total.value=data.total;if(page.value>1&&!data.items.length){page.value--;return loadRows()}}catch(e){if(e.code!=='ERR_CANCELED'&&id===generation)listError.value=errorText(e,'公告读取失败')}finally{if(id===generation)loading.value=false}}
function changeArchive(value){if(archived.value===value)return;archived.value=value;page.value=1;loadRows()}
async function newDraft(){if(saving.value||opening.value||!await canDiscard())return;selected.value=null;Object.assign(form,blank());baseline.value=JSON.stringify(form);editing.value=true;saveError.value='';conflict.value=false;await router.replace({query:{}});reveal()}
async function openItem(id,reload=false){if(saving.value||opening.value||(!reload&&selected.value?.id===id))return;if(!await canDiscard())return;opening.value=true;try{const {data}=await api.get('/admin/announcements/'+id);if(disposed)return;apply(data);await router.replace({query:{id}});reveal()}catch(e){toast(errorText(e,'公告读取失败'),'error')}finally{opening.value=false}}
async function closeEditor(){if(saving.value||!await canDiscard())return;editing.value=false;selected.value=null;await router.replace({query:{}})}
async function save(){if(!canEdit.value||saving.value||!formElement.value?.reportValidity())return;saving.value=true;saveError.value='';conflict.value=false;const fresh=!selected.value;try{const {data}=selected.value?await api.put('/admin/announcements/'+selected.value.id,{...payload(),version:selected.value.version}):await api.post('/admin/announcements',payload());if(disposed)return;apply(data);if(fresh){page.value=1;query.value='';archived.value=false}await router.replace({query:{id:data.id}});toast('草稿已保存，首页内容尚未改变','success');await loadRows()}catch(e){saveError.value=errorText(e,'保存失败，输入仍保留');conflict.value=e.response?.status===409}finally{saving.value=false}}
async function transition(action){if(!canEdit.value||saving.value||dirty.value||!selected.value)return;const prompts={publish:['确认发布这份草稿？','发布快照将替换上次版本，并按设置的时间在首页展示。','确认发布'],withdraw:['从首页撤下这条公告？','公告停止对外展示，草稿和记录保留。','确认撤下'],archive:['归档这条公告？','发布内容会同时撤下，之后可从归档箱恢复为草稿。','确认归档'],restore:['恢复为草稿？','恢复后不会自动出现在首页，需要再次确认发布。','恢复草稿']};const [title,message,label]=prompts[action];if(!await confirmAction({title,message,label,danger:['withdraw','archive'].includes(action)}))return;saving.value=true;saveError.value='';try{const {data}=await api.post(`/admin/announcements/${selected.value.id}/${action}`,null,{params:{version:selected.value.version}});if(disposed)return;apply(data);toast({publish:'公告已发布，将按设定时间展示',withdraw:'公告已撤下',archive:'公告已归档',restore:'已恢复为草稿'}[action],'success');await loadRows()}catch(e){saveError.value=errorText(e,'操作失败，请重试');conflict.value=e.response?.status===409}finally{saving.value=false}}
function unload(event){if(localStorage.getItem('harness_access')&&(dirty.value||saving.value)){event.preventDefault();event.returnValue=''}}
onBeforeRouteLeave(()=>!localStorage.getItem('harness_access')?true:saving.value?(toast('正在保存，请稍候','info'),false):canDiscard())
onMounted(()=>{loadRows();if(typeof route.query.id==='string')openItem(route.query.id);window.addEventListener('beforeunload',unload)})
onBeforeUnmount(()=>{disposed=true;controller?.abort();window.removeEventListener('beforeunload',unload)})
</script>
<style scoped src="../../assets/announcements-admin.css"></style>
