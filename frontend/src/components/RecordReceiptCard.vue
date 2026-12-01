<template><button type="button" class="order-button" :disabled="loading" @click="open">包裹签收二维码 ▦</button><dialog ref="dialog" class="order-small-dialog order-receipt-dialog" aria-labelledby="receipt-card-title" @close="clear"><h2 id="receipt-card-title">签收二维码</h2><p>新版二维码会提示重复访问及已有签收状态。客户仍需核对手机号后四位、完成验证码并主动确认，扫码本身不会确认收货。</p><img v-if="preview" :src="preview" alt="本订单签收二维码"/><label>二维码对应链接<input :value="short||link" readonly aria-label="签收链接" @focus="$event.target.select()"/></label><p class="order-small-note">生成短链会将原签收链接保存到独立短链服务。短链不绕过任何验证，也不会自动签收；短链有效性受服务策略影响。</p><div class="order-form-actions"><button type="button" class="order-button primary" :disabled="loading||!link||!!short" @click="shorten">{{ short?'已使用短链':'改用短链及二维码' }}</button><button v-if="short" type="button" class="order-text-button" :disabled="loading" @click="useOriginal">恢复原链接</button></div><p class="order-small-note">预览、复制与下载使用同一链接。请先用另一部手机确认链接可访问，再打印放入包裹。</p><p v-if="error" class="order-error" role="alert">{{ error }}</p><footer class="order-form-actions"><button type="button" class="order-button" @click="copy">复制链接</button><button type="button" class="order-button" :disabled="loading" @click="download('svg')">下载二维码 SVG</button><button type="button" class="order-button primary" :disabled="loading" @click="download('pdf')">下载打印卡 PDF</button><button type="button" class="order-text-button" @click="dialog.close()">关闭</button></footer></dialog></template>
<script setup>
import {onBeforeUnmount,ref,watch} from 'vue'
import api from '../api/client'
import {copyOrderText} from '../utils/records'
import {shortenOrderLink,orderQrSvg,shortReceiptPdf,downloadOrderBlob} from '../utils/orderShare'
import {useSiteStore} from '../stores/site'
import {toast,errorText} from '../stores/toast'
const props=defineProps({orderId:String,number:String}),site=useSiteStore()
const dialog=ref(null),preview=ref(''),link=ref(''),short=ref(''),loading=ref(false),error=ref('')
let generation=0,controller,originalBlob=null
async function get(format,signal){return api.get(`/admin/orders/${props.orderId}/receipt-card`,{params:{format},responseType:'blob',signal})}
function setPreview(blob){if(preview.value)URL.revokeObjectURL(preview.value);preview.value=URL.createObjectURL(blob)}
async function open(){clear();const turn=++generation;controller=new AbortController();loading.value=true;try{const {data,headers}=await get('svg',controller.signal);if(turn!==generation)return;originalBlob=data;setPreview(data);link.value=headers['x-receipt-url']||'';dialog.value.showModal()}catch(e){if(turn===generation)toast(errorText(e,'二维码生成失败，请稍后重试'),'error')}finally{if(turn===generation)loading.value=false}}
async function shorten(){if(loading.value||short.value)return;const turn=++generation,target=link.value;controller=new AbortController();loading.value=true;error.value='';try{const value=await shortenOrderLink(target,{source:'orders-receipt',signal:controller.signal});const svg=await orderQrSvg(value);if(turn!==generation)return;short.value=value;setPreview(new Blob([svg],{type:'image/svg+xml'}))}catch(e){if(turn===generation)error.value=e.message}finally{if(turn===generation)loading.value=false}}
function useOriginal(){short.value='';error.value='';if(originalBlob)setPreview(originalBlob)}
async function download(format){if(loading.value)return;const turn=++generation,target=short.value||link.value,usingShort=!!short.value;controller=new AbortController();loading.value=true;error.value='';try{
 // Keep the existing server permission check and download audit for both formats.
 const {data}=await get(format,controller.signal);if(turn!==generation)return;
 const blob=usingShort?(format==='svg'?new Blob([await orderQrSvg(target)],{type:'image/svg+xml'}):await shortReceiptPdf(target,props.number,site.site_name)):data;
 if(turn!==generation)return;downloadOrderBlob(blob,`Harness-confirmation-${props.number}.${format}`)
 }catch(e){if(turn===generation)error.value=errorText(e,'文件生成失败，请稍后重试')}finally{if(turn===generation)loading.value=false}}
async function copy(){toast(await copyOrderText(short.value||link.value)?'签收链接已复制':'请选中链接手动复制')}
function clear(){generation++;controller?.abort();if(preview.value)URL.revokeObjectURL(preview.value);preview.value='';link.value='';short.value='';originalBlob=null;loading.value=false;error.value=''}
watch(()=>props.orderId,()=>{if(dialog.value?.open)dialog.value.close();clear()});onBeforeUnmount(clear)
</script>
