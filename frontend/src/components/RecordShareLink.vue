<template><div class="record-share-link"><label>{{ label }}<input :value="short||url" readonly :aria-label="label" @focus="$event.target.select()"/></label><p v-if="sensitive" class="order-small-note">生成短链会把包含访问令牌的完整链接保存到独立短链服务，公开元数据也可返回原链接；持有它的人可查询。请仅发给客户，撤销原链接仍会使查询失效。</p><p v-else class="order-small-note">生成短链会保存完整原链接；手机号后四位、验证码等原有验证保持不变。</p><div class="order-form-actions"><button type="button" class="order-button primary" :disabled="pending||!url||!!qr" @click="generate">{{ pending?'正在生成…':qr?'短链已生成':short?'重试生成二维码':'生成短链及二维码' }}</button><button type="button" class="order-button" :disabled="!url" @click="copy">{{ short?'复制短链':'复制原链接' }}</button><button v-if="short" type="button" class="order-text-button" @click="copyOriginal">复制原链接</button><button v-if="qr" type="button" class="order-button" @click="saveQr">下载二维码 SVG</button></div><img v-if="qr" :src="qr" :alt="label+'二维码'" class="record-share-qr"/><p v-if="error" class="order-error" role="alert">{{ error }}</p><p v-if="short" class="order-small-note">短链有效性受服务策略影响，不延长原链接权限。<span v-if="sensitive">订单服务仍只保存令牌摘要；短链服务会保存完整目标。</span></p></div></template>
<script setup>
import {ref,watch,onBeforeUnmount} from 'vue'
import {shortenOrderLink,orderQrSvg,downloadOrderBlob} from '../utils/orderShare'
import {copyOrderText} from '../utils/records'
import {toast} from '../stores/toast'
const props=defineProps({url:{type:String,default:''},label:{type:String,default:'查询链接'},source:{type:String,default:'orders-query'},sensitive:Boolean})
const short=ref(''),qr=ref(''),error=ref(''),pending=ref(false);let controller,turn=0,svg=''
function reset(){turn++;controller?.abort();if(qr.value)URL.revokeObjectURL(qr.value);short.value='';qr.value='';error.value='';pending.value=false;svg=''}
async function generate(){if(pending.value||qr.value)return;controller=new AbortController();const current=++turn,target=props.url;pending.value=true;error.value='';try{const result=short.value||await shortenOrderLink(target,{source:props.source,signal:controller.signal});if(current!==turn)return;short.value=result;svg=await orderQrSvg(result);if(current!==turn)return;qr.value=URL.createObjectURL(new Blob([svg],{type:'image/svg+xml'}))}catch(e){if(current===turn)error.value=e.message}finally{if(current===turn)pending.value=false}}
async function copy(){toast(await copyOrderText(short.value||props.url)?'链接已复制':'复制失败，请选择输入框手动复制')}
async function copyOriginal(){toast(await copyOrderText(props.url)?'原链接已复制':'请手动复制原链接')}
function saveQr(){downloadOrderBlob(new Blob([svg],{type:'image/svg+xml'}),'Harness-query-qr.svg')}
watch(()=>props.url,reset);onBeforeUnmount(reset)
</script>
<style scoped>.record-share-link{margin:12px 0 24px}.record-share-link label{display:grid;gap:8px;font-size:13px}.record-share-link input{width:100%;min-width:0}.record-share-qr{display:block;width:220px;max-width:100%;margin:16px auto;background:white;padding:10px;border-radius:8px}</style>
