<template><div class="code-markdown"><template v-for="(block,index) in blocks" :key="index"><pre v-if="block.type==='code'"><code>{{block.text}}</code></pre><component :is="'h'+block.level" v-else-if="block.type==='heading'"><template v-for="(part,i) in inline(block.text)" :key="i"><code v-if="part.code">{{part.text}}</code><template v-else>{{part.text}}</template></template></component><component :is="block.ordered?'ol':'ul'" v-else-if="block.type==='list'"><li v-for="(item,i) in block.items" :key="i"><template v-for="(part,j) in inline(item)" :key="j"><code v-if="part.code">{{part.text}}</code><template v-else>{{part.text}}</template></template></li></component><p v-else><template v-for="(part,i) in inline(block.text)" :key="i"><code v-if="part.code">{{part.text}}</code><template v-else>{{part.text}}</template></template></p></template></div></template>
<script setup>
import {computed} from 'vue'
const props=defineProps({text:{type:String,default:''}})
function inline(text){return text.split(/(`[^`]+`)/g).map(t=>t.startsWith('`')&&t.endsWith('`')?{text:t.slice(1,-1),code:true}:{text:t})}
const blocks=computed(()=>{
 const out=[];let fence=false,buf=[],list=null
 function flush(){if(buf.length){out.push({type:fence?'code':'text',text:buf.join('\n')});buf=[]}if(list){out.push(list);list=null}}
 for(const line of props.text.split('\n')){
  if(line.startsWith('```')){flush();fence=!fence;continue}
  if(fence){buf.push(line);continue}
  const heading=/^(#{1,6}) (.*)$/.exec(line),item=/^\s*(?:([-*]) |(\d+)\. )(.*)$/.exec(line)
  if(heading){flush();out.push({type:'heading',level:Math.min(4,heading[1].length),text:heading[2]})}
  else if(item){if(buf.length)flush();const ordered=!!item[2];if(list&&list.ordered!==ordered)flush();if(!list)list={type:'list',ordered,items:[]};list.items.push(item[3])}
  else if(!line.trim())flush()
  else {if(list)flush();buf.push(line)}
 }
 flush();return out
})
</script>
