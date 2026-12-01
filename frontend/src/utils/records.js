export const stages={confirmed:'已确认',in_progress:'进行中',ready:'待交付',shipped:'已发货',received:'已收货',delivered:'已交付',completed:'已完成',on_hold:'暂缓',cancelled:'已取消'}
export const kinds={physical:'实体商品',custom:'定制商品',service:'服务事项',other:'其他订单'}
export const eventKinds={created:'确认登记',edited:'资料调整',progress:'进度更新',status:'阶段调整',note:'内部备注',shipment:'发货记录',correction:'补充更正',payment:'收退款登记',payment_void:'登记冲销',attachment:'图片留存',link_policy:'链接策略',link_issue:'生成专用链接',link_revoke:'撤销专用链接',receipt:'客户确认收货',archive:'归档订单',restore:'恢复订单'}
export const channels={wechat:'微信',alipay:'支付宝',bank:'银行转账',cash:'现金',other:'其他'}
export const money=value=>new Intl.NumberFormat('zh-CN',{style:'currency',currency:'CNY'}).format((value||0)/100)
export const orderTime=value=>value?new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',dateStyle:'medium',timeStyle:'medium',hour12:false}).format(new Date(/[zZ]|[+-]\d\d:\d\d$/.test(value)?value:value+'Z')):'—'
export const localOrderTime=value=>value?new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Shanghai',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',second:'2-digit'}).format(new Date(value)).replace(' ','T'):''
export const isoOrderTime=value=>value?new Date((value.length===16?value+':00':value)+'+08:00').toISOString():null
export const safeTracking=url=>{try{const parsed=new URL(url);return parsed.protocol==='https:'&&parsed.hostname==='www.kuaidi100.com'&&!parsed.username&&!parsed.password?parsed.href:null}catch{return null}}
export function queryLink(number,base=''){let url;try{url=new URL(base||'/lookup',location.origin);if(url.origin!==location.origin&&url.protocol!=='https:')throw new Error();if(url.username||url.password)throw new Error()}catch{url=new URL('/lookup',location.origin)}url.pathname='/lookup';url.search='';url.hash='ref='+encodeURIComponent(number);return url.href}
export async function copyOrderText(value){try{await navigator.clipboard.writeText(value);return true}catch{return false}}
export function accessLink(token,base=''){const url=new URL(queryLink('',base));url.hash='access='+encodeURIComponent(token);return url.href}
export const linkStatuses={available:'可使用',revoked:'已撤销',replaced:'策略已重置',expired:'已到期',disabled:'通道已关闭'}
// A retry of an unconfirmed write reuses its identifier, including after a network timeout.
export function newRequestKey(){if(globalThis.crypto?.randomUUID)return crypto.randomUUID();const bytes=new Uint8Array(16);if(!globalThis.crypto?.getRandomValues)throw new Error('浏览器版本过旧，请更新浏览器后重试');crypto.getRandomValues(bytes);bytes[6]=(bytes[6]&15)|64;bytes[8]=(bytes[8]&63)|128;const hex=Array.from(bytes,v=>v.toString(16).padStart(2,'0')).join('');return `${hex.slice(0,8)}-${hex.slice(8,12)}-${hex.slice(12,16)}-${hex.slice(16,20)}-${hex.slice(20)}`}
export function mutationIdentity(){let previous='',key='';return body=>{const signature=JSON.stringify(body);if(signature!==previous){previous=signature;key=newRequestKey()}return {...body,request_key:key}}}

export const deliveryModes={shipping:'快递发货',digital:'数字交付',pickup:'线下自提',service:'服务履行',other:'其他交付'}
export const shippingOrder=order=>(order.delivery_mode||(order.kind==='service'?'service':'shipping'))==='shipping'
export const stageMessage=order=>({confirmed:'订单已确认，等待安排处理。',in_progress:'订单正在处理中，有新的进度会更新在这里。',ready:shippingOrder(order)?'已准备交付，等待发货安排。':'已准备交付，请按原沟通方式核对交付安排。',shipped:'包裹已发出，物流详情以承运方查询为准。',received:'已登记收货，后续事项可通过原沟通渠道核对。',delivered:'已登记交付，请核对实际收到的内容。',completed:'本订单已处理完成，历史记录仍可查询。',cancelled:'本订单已取消，相关说明请查看最新记录。',on_hold:'订单暂缓处理，请查看最新说明或联系管理人。'}[order.stage]||'最新进展会更新在这里。')

export const publicEventKinds={created:'记录建立',edited:'资料更新',progress:'进度更新',status:'阶段更新',note:'补充说明',shipment:'发货记录',correction:'补充更正',payment:'收退款登记',payment_void:'登记冲销',attachment:'图片更新',receipt:'收货确认',archive:'记录归档',restore:'记录恢复'}
export function publicStageLabel(record){return {confirmed:'已登记',in_progress:'进行中',ready:'准备完成',shipped:'已发货',received:'已确认收货',delivered:'已完成交接',completed:'已完成',on_hold:'暂缓处理',cancelled:'已关闭'}[record.stage]||'状态待更新'}
export function publicStageMessage(record){return {confirmed:'此记录已建立，等待后续更新。',in_progress:'正在处理，后续更新会记录在下方。',ready:'已准备完成，等待发送或交接。',shipped:'物品已发货，可在下方查看物流追踪信息。',received:'已登记本人确认收货。',delivered:'已登记本阶段交接完成。',completed:'本记录已完成。',on_hold:'当前暂缓，说明以更新记录为准。',cancelled:'当前记录已关闭。'}[record.stage]||'请查看下方更新记录。'}
