<template><article class="order-access-card"><span class="order-access-icon" :class="{denied:denied}">{{ denied?'!':'↗' }}</span><div class="order-access-copy"><header><strong>{{ names[entry.result]||'访问订单' }}</strong><time>{{ orderTime(entry.created_at) }}</time></header><p>{{ entry.device_label||'设备信息未解析' }}</p><span>{{ entry.region_label||'地区未知' }}</span><router-link v-if="entry.order_id" :to="`/records/${entry.order_id}`">订单 {{ entry.order_number||'详情' }} →</router-link><details><summary>IP 与浏览器详情</summary><dl><dt>IP 地址</dt><dd>{{ entry.ip||'未记录' }}</dd><dt>浏览器标识（User-Agent）</dt><dd>{{ entry.device||'未记录' }}</dd></dl><small>地区来自离线 IP 数据库，可能受代理、运营商出口影响；内网地址无法确定访客位置。</small></details></div></article></template>
<script setup>
import {computed} from 'vue'
import {orderTime} from '../utils/records'
const props=defineProps({entry:{type:Object,required:true}})
const names={receipt_scan:'打开签收二维码',authorized:'校验后查看订单',denied:'查询校验未通过',updated_view:'获取最新进度',image_view:'查看进度图片',link_authorized:'通过专用链接查看',link_denied:'专用链接已失效或未通过',receipt_verified:'签收身份核对通过',receipt_confirmed:'客户确认收货'}
const denied=computed(()=>props.entry.result.includes('denied'))
</script>
