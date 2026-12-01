<template>
  <div class="website-console">
    <header class="console-heading"><div><h1>网站管理</h1><p>管理首页公告、作品与站点资料。</p></div><router-link class="console-visit" to="/" target="_blank" rel="noopener">查看网站 <span>↗</span></router-link></header>
    <div class="console-intro"><div class="console-monogram">{{ (site.site_name || 'H').slice(0,1) }}<span>_</span></div><div><span class="console-eyebrow">站点信息</span><h2>{{ site.site_name }}</h2><p>{{ site.site_description }}</p></div><span class="console-role">{{ account.roleLabel }}</span></div>
    <section class="console-tools" aria-label="网站管理入口">
      <router-link v-for="item in tools" :key="item.to" :to="item.to" class="console-tool"><span class="console-tool-icon"><AppIcon :name="item.icon" /></span><span class="console-tool-no">{{ item.number }}</span><h2>{{ item.title }}<span>↗</span></h2><p>{{ item.text }}</p><b>{{ item.action }} →</b></router-link>
    </section>
    <div class="console-columns">
      <section class="console-panel"><header><div><h2>最近更新的公告</h2></div><router-link to="/admin/announcements">全部公告 →</router-link></header><p v-if="error" class="console-error" role="alert">{{ error }} <button @click="load">重新加载</button></p><p v-else-if="loading" class="console-empty">正在读取公告…</p><p v-else-if="!items.length" class="console-empty">暂无公告。可在“首页公告”中新建并发布。</p><router-link v-for="item in items" :key="item.id" :to="`/admin/announcements?id=${item.id}`" class="console-recent"><span><strong>{{ item.draft.title }}</strong><small>{{ item.has_changes ? '有尚未发布的修改' : states[item.state] }}</small></span><b :class="`state-${item.state}`">{{ states[item.state] }}</b><span>↗</span></router-link></section>
      <section class="console-panel"><header><div><h2>公开信息</h2></div><router-link to="/admin/settings">编辑 →</router-link></header><dl class="console-facts"><div><dt>联系邮箱</dt><dd>{{ site.contact_email || '待填写' }}</dd></div><div><dt>运营者</dt><dd>{{ site.operator_name || '待填写真实名称' }}</dd></div><div><dt>ICP备案</dt><dd>{{ site.icp_number || '尚未填写' }}</dd></div><div><dt>公安备案</dt><dd>{{ site.police_record_number || '尚未填写' }}</dd></div></dl><p class="console-caption">这里显示已保存资料。填写备案号码不会代为办理备案或改变访问范围。</p></section>
    </div>
    <section class="console-shortcuts" aria-label="维护快捷入口"><router-link v-for="item in shortcuts" :key="item.to" :to="item.to"><AppIcon :name="item.icon"/><span>{{ item.title }}<small>{{ item.text }}</small></span><span>→</span></router-link></section>
  </div>
</template>
<script setup>
import { computed, onMounted, onBeforeUnmount, ref } from 'vue'
import AppIcon from '../../components/AppIcon.vue'
import { useSiteStore } from '../../stores/site'
import { useAccountStore } from '../../stores/account'
import api from '../../api/client'
import { errorText } from '../../stores/toast'
const site=useSiteStore(),account=useAccountStore(),items=ref([]),loading=ref(true),error=ref('')
let controller
const states={draft:'草稿',live:'展示中',scheduled:'待生效',expired:'已到期',archived:'已归档'}
const tools=computed(()=>[
 {to:'/admin/announcements',number:'01',icon:'file',title:'首页公告',text:'编辑草稿、定时发布或撤下首页公告。',action:'管理公告'},
 ...(account.isSuperAdmin?[{to:'/admin/projects',number:'02',icon:'layers',title:'作品内容',text:'新建、编辑、预览和发布作品。',action:'管理作品'}]:[]),
 ...(account.isSuperAdmin?[{to:'/admin/sessions',number:'03',icon:'shield',title:'会话与安全',text:'查看登录会话、安全事件，执行强制下线。',action:'管理会话'}]:[]),
 {to:'/admin/settings',number:'04',icon:'settings',title:'站点资料',text:'修改网站名称、介绍、联系方式与备案展示。',action:'编辑资料'},
])
const shortcuts=computed(()=>[{to:'/records',icon:'layers',title:'独立订单工作台',text:'推进订单、记录收退款与留存凭证'},{to:'/admin/maintenance',icon:'shield',title:'维护与访问',text:'安排维护窗口与账号限制'},{to:'/status',icon:'activity',title:'运行状态页',text:'公开汇总服务检查结果'},{to:'/admin/analytics',icon:'activity',title:'流量概览',text:'查看页面浏览、来源与设备统计'},{to:'/admin/users',icon:'users',title:'用户与账号',text:'创建账号，管理访问权限'},{to:'/admin/dashboard',icon:'monitor',title:'运行概览',text:'查看系统与安全状态'},{to:'/admin/audit',icon:'shield',title:'操作记录',text:'追踪后台的重要修改'}].filter(item=>!['/records','/admin/maintenance'].includes(item.to)||account.isSuperAdmin))
async function load(){controller?.abort();controller=new AbortController();loading.value=true;error.value='';try{items.value=(await api.get('/admin/announcements',{params:{page_size:5},signal:controller.signal})).data.items||[]}catch(e){if(e.code!=='ERR_CANCELED')error.value=errorText(e,'公告读取失败')}finally{loading.value=false}}
onMounted(load);onBeforeUnmount(()=>controller?.abort())
</script>
<style scoped src="../../assets/website-console.css"></style>
