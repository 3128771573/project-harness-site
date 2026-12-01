<template><button type="button" class="order-contact-button" @click="dialog.showModal()">联系管理员</button><dialog ref="dialog" class="order-small-dialog order-contact-dialog" :aria-labelledby="titleId"><header><h2 :id="titleId">联系管理员</h2><button type="button" aria-label="关闭联系面板" @click="dialog.close()">×</button></header><p>如需核对记录，请通过原沟通渠道联系并提供编号。请勿发送专用查询链接、密码或其他敏感信息。</p><div v-if="number" class="order-contact-number"><span>当前编号</span><strong>{{ number }}</strong><button @click="copy(number,'编号')">复制</button></div><section v-if="email"><h3>电子邮箱</h3><input :value="email" readonly aria-label="管理员联系邮箱" @focus="$event.target.select()"/><div><button class="order-button" @click="copy(email,'邮箱')">复制邮箱</button><a class="order-text-button" :href="emailHref(email)">发送邮件 ↗</a></div></section><a v-if="github" class="order-button order-contact-github" :href="github" target="_blank" rel="noopener noreferrer">查看 GitHub 主页 ↗</a><p v-if="!email&&!github">公开联系方式暂未配置，请通过原沟通渠道联系。</p><p v-if="message" role="status">{{ message }}</p></dialog></template>
<script setup>
import {computed,ref,useId} from 'vue'
import {useSiteStore} from '../stores/site'
import {emailHref,githubProfile,publicEmail} from '../utils/contact'
import {copyOrderText} from '../utils/records'
defineProps({number:String})
const titleId='order-contact-'+useId(),site=useSiteStore(),dialog=ref(null),message=ref(''),email=computed(()=>publicEmail(site.contact_email)),github=computed(()=>githubProfile(site.github_url))
async function copy(value,label){message.value=await copyOrderText(value)?label+'已复制':'自动复制不可用，请长按或选中内容手动复制。'}
</script>
