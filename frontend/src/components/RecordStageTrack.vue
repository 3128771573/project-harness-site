<template><section class="order-stage-track" :aria-label="interactive?'订单重要阶段':'记录阶段'"><header><div><h2>{{ order.stage==='cancelled'?'记录已关闭':order.stage==='on_hold'?'暂缓处理':'处理阶段' }}</h2></div><span v-if="interactive">{{ order.stage_label||stages[order.stage] }}</span></header><p v-if="!interactive" class="order-stage-swipe-hint">左右滑动查看各个阶段</p><ol ref="track" tabindex="0"><li v-for="(step,index) in steps" :key="step.key" :class="{current:order.stage===step.key,done:index<currentIndex&&recorded[step.key],history:index>currentIndex&&recorded[step.key]}"><component :is="interactive?'button':'div'" type="button" @click="interactive&&$emit('choose',step.key)"><span class="order-step-mark">{{ index<currentIndex&&recorded[step.key]?'✓':String(index+1).padStart(2,'0') }}</span><strong>{{ step.name }}</strong><time v-if="recorded[step.key]">{{ orderTime(recorded[step.key].occurred_at) }}</time><small v-else>{{ order.stage===step.key?'当前阶段':index<currentIndex?'未单独登记':'尚未登记' }}</small></component></li></ol><p v-if="interactive">点击阶段填写更新，保存后生效。未登记的阶段不会标记为完成。</p></section></template>
<script setup>
import "../assets/records-workspace.css"
import {computed,ref,watch,nextTick,onMounted} from 'vue'
import {orderTime,stages,shippingOrder} from '../utils/records'
const props=defineProps({order:{type:Object,required:true},interactive:Boolean})
defineEmits(['choose'])
const steps=computed(()=>props.interactive?[{key:'confirmed',name:'订单确认'},{key:'in_progress',name:'处理中'},{key:'ready',name:shippingOrder(props.order)?'待发货':'待交付'},...(shippingOrder(props.order)?[{key:'shipped',name:'已发货'},{key:'received',name:'已确认收货'}]:[{key:'delivered',name:props.order.delivery_mode==='pickup'?'已自提':'已交付'}]),{key:'completed',name:'已完成'}]:[{key:'confirmed',name:'已登记'},{key:'in_progress',name:'进行中'},{key:'ready',name:'准备完成'},...(shippingOrder(props.order)?[{key:'shipped',name:'已发货'},{key:'received',name:'已确认收货'}]:[{key:'delivered',name:'已完成交接'}]),{key:'completed',name:'已完成'}])
const recorded=computed(()=>{const result={};for(const event of [...(props.order.events||[])].sort((a,b)=>a.seq-b.seq)){const stage=event.payload.stage||(event.kind==='shipment'?'shipped':null);if(stage)result[stage]=event};return result})
const track=ref(null)
async function revealCurrent(){await nextTick();if(!window.matchMedia('(max-width:700px)').matches)return;const list=track.value,item=list?.querySelector('.current');if(item)list.scrollTo({left:list.scrollLeft+item.getBoundingClientRect().left-list.getBoundingClientRect().left-(list.clientWidth-item.clientWidth)/2,behavior:'auto'})}
watch(()=>props.order.stage,revealCurrent);onMounted(revealCurrent)
const currentIndex=computed(()=>steps.value.findIndex(s=>s.key===props.order.stage))
</script>

