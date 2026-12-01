<template>
  <figure class="region-map">
    <div class="region-map-image"><svg :viewBox="viewBox" role="img" :aria-label="point ? `${point.name}的区域中心示意图，不是设备坐标` : '地区未知，不显示定位标记'" preserveAspectRatio="xMidYMid slice"><defs><pattern :id="patternId" width="16" height="16" patternUnits="userSpaceOnUse"><path d="M16 0H0V16" fill="none" stroke="currentColor" stroke-width=".25" opacity=".22" /></pattern></defs><rect x="-200" y="-200" width="1200" height="800" fill="var(--map-water)"/><image href="/maps/land.svg" x="0" y="0" width="720" height="360" opacity=".68"/><rect x="0" y="0" width="720" height="360" :fill="`url(#${patternId})`"/><g v-if="point" :transform="`translate(${x} ${y})`"><circle r="24" fill="#4085d8" opacity=".12"/><circle r="12" fill="#4085d8" opacity=".13"/><circle r="3" fill="#3e86df" stroke="#fff" stroke-width="1.1"/></g></svg><span class="region-map-chip">{{ point ? '区域中心示意' : '暂无可用地区' }}</span></div>
    <figcaption><strong>{{ location?.label || '地区未知' }}</strong><span>IP 库结果可能受代理、运营商出口影响。地图只示意国家/地区中心，无法表示设备位置；不获取 GPS。轮廓：Natural Earth。</span></figcaption>
  </figure>
</template>
<script setup>
import { computed, useId } from 'vue'
import centers from '../utils/country-centers.json'
const props=defineProps({location:Object}),patternId='map-'+useId().replace(/[^a-z0-9]/gi,'')
const point=computed(()=>centers[props.location?.country_code]||(props.location?.country==='中国'?centers.CN:null))
const x=computed(()=>point.value?(point.value.longitude+180)*2:360),y=computed(()=>point.value?(90-point.value.latitude)*2:180)
const viewBox=computed(()=>point.value?`${x.value-105} ${y.value-58} 210 116`:'0 0 720 360')
</script>
<style scoped>
.region-map{margin:0;border:1px solid var(--border-color);border-radius:15px;overflow:hidden;background:var(--bg-card);--map-water:#dce9e5}.region-map-image{height:190px;position:relative;overflow:hidden;color:#4d7e67}.region-map-image svg{width:100%;height:100%;display:block}.region-map-chip{position:absolute;left:13px;top:13px;border:1px solid #ffffffa0;border-radius:20px;padding:5px 10px;background:#ffffffe0;color:#3b6156;backdrop-filter:blur(8px);font-size:9px}.region-map figcaption{padding:16px}.region-map strong{font-size:13px;font-weight:550;display:block;margin-bottom:8px;overflow-wrap:anywhere}.region-map figcaption span{display:block;font-size:10px;line-height:1.9;color:var(--text-secondary)}:global(html[data-theme=dark] .region-map){--map-water:#182e31}:global(html[data-theme=dark] .region-map-image image){opacity:.38}
</style>
