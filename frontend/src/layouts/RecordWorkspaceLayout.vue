<template><div class="records"><header class="ow-header"><router-link to="/records" class="ow-brand"><BrandLogo size="sm"/><span>{{ site.site_name }}<b>订单工作台</b></span></router-link><nav aria-label="订单工作台导航"><router-link to="/records" :class="{selected:!route.query.view&&route.params.id!=='new'}">订单总览</router-link><router-link to="/records/new" :class="{selected:route.params.id==='new'}">新建订单</router-link><router-link to="/records?view=audit" :class="{selected:route.query.view==='audit'}">查询记录</router-link></nav><div class="ow-tools"><ThemeSwitcher/><router-link to="/dashboard">个人空间 ↗</router-link></div></header><main id="records-main" class="ow-main"><router-view/></main><footer class="ow-footer"><span>{{ site.site_name }} · 订单工作台 · 仅超级管理员可用</span><router-link to="/lookup" target="_blank" rel="noopener">客户查询页 ↗</router-link><router-link to="/admin/website">网站后台 ↗</router-link></footer></div></template>
<script setup>
import "../assets/records-workspace.css"
import {onMounted} from 'vue'
import {useRoute} from 'vue-router'
import BrandLogo from '../components/BrandLogo.vue'
import ThemeSwitcher from '../components/ThemeSwitcher.vue'
import {useSiteStore} from '../stores/site'
import {useAccountStore} from '../stores/account'
const route=useRoute(),site=useSiteStore(),account=useAccountStore()
onMounted(()=>account.load().catch(()=>{}))
</script>

