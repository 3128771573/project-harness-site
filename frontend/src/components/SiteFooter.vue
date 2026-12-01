<template>
  <footer class="site-footer" :class="{ 'site-footer--minimal': minimal }">
    <nav v-if="minimal" aria-label="页脚链接"><a v-if="feedbackHref" :href="feedbackHref">联系与反馈</a><router-link to="/privacy">隐私说明</router-link></nav>
    <template v-else>
      <nav aria-label="页脚导航"><router-link to="/">首页</router-link><router-link to="/projects">作品</router-link><router-link v-if="site.public_interactions_enabled" to="/demo">展示</router-link><router-link to="/docs">网站说明</router-link><router-link to="/privacy">隐私说明</router-link><a href="https://status.platformharness.ltd/">运行状态</a><router-link to="/privacy#choices">访问统计设置</router-link></nav>
      <ContactLinks compact />
      <p>© {{ year }} {{ site.operator_name || site.site_name }} · 个人自用</p>
    </template>
    <a v-if="site.icp_number" href="https://beian.miit.gov.cn/" target="_blank" rel="noopener noreferrer">{{ site.icp_number }}</a>
    <a v-if="policeCode" class="police-record" :href="`https://beian.mps.gov.cn/#/query/webSearch?code=${policeCode}`" target="_blank" rel="noopener noreferrer">
      <img v-if="policeIcon" :src="policeIcon" alt="" width="20" height="20" @error="iconFailed = true" />{{ site.police_record_number }}
    </a>
  </footer>
</template>
<script setup>
import { useSiteStore } from '../stores/site'
import ContactLinks from './ContactLinks.vue'
import { computed, ref, watch } from 'vue'
import { emailHref } from '../utils/contact'
defineProps({ minimal: Boolean })
const site = useSiteStore()
const feedbackHref = computed(() => emailHref(site.contact_email))
const year = new Date().getFullYear()
const iconFailed = ref(false)
const policeCode = computed(() => site.police_record_number.match(/^[\u4e00-\u9fff]{1,6}公网安备([0-9]{14})号$/)?.[1] || '')
const policeIcon = computed(() => !iconFailed.value && /^\/record-icons\/[A-Za-z0-9_-]+\.png$/.test(site.police_record_icon) ? site.police_record_icon : '')
watch(() => site.police_record_icon, () => { iconFailed.value = false })
</script>
<style scoped>
.site-footer { text-align: center; padding: 22px 16px; color: var(--text-secondary); font-size: 12px; border-top: 1px solid var(--border-color); background: var(--bg-primary); }
.site-footer > a { display: inline-block; margin-top: 5px; color: var(--text-secondary); text-decoration: underline; text-underline-offset: 3px; }
.site-footer nav { display: flex; flex-wrap:wrap; justify-content: center; gap: 12px 22px; margin-bottom: 12px; }
.site-footer .police-record { display:flex; align-items:center; justify-content:center; gap:6px; }
.site-footer .police-record img { object-fit:contain; flex-shrink:0; }
.site-footer > a,.site-footer p { overflow-wrap:anywhere; }
.site-footer nav a { color: var(--text-secondary); }
.site-footer--minimal { display: flex; flex-wrap: wrap; align-items: center; justify-content: center; gap: 4px 16px; padding: 12px 0 3px; }
.site-footer--minimal nav { margin: 0; gap: 16px; }
.site-footer--minimal > a { margin: 0; }
.site-footer--minimal a { min-height: 36px; display: inline-flex; align-items: center; }
</style>
