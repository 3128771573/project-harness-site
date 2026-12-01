<template>
  <section ref="card" class="home-weather" aria-labelledby="home-weather-title" data-nosnippet>
    <header class="weather-heading"><h2 id="home-weather-title">天气</h2><button class="weather-refresh" type="button" :disabled="loading||locationLoading" aria-label="刷新天气" @click="refresh"><AppIcon name="refresh" :class="{'is-loading':loading}"/></button></header>
    <div class="weather-place"><h3>{{ target?.displayName || target?.city || '城市天气' }}</h3><button type="button" class="weather-city-toggle" :aria-expanded="cityEditor" aria-controls="weather-city-editor" @click="toggleCity">切换城市</button></div>
    <p class="weather-location-note">{{ manualCity?'已选城市 · 仅本页有效':locationLoading?'正在估算地区…':'IP 估算 · 仅供参考' }}</p>
    <div v-if="cityEditor" id="weather-city-editor" class="weather-city-editor">
      <form @submit.prevent="search"><label for="weather-city">城市或区县名称</label><div class="city-search-row"><input id="weather-city" ref="cityInput" v-model.trim="cityQuery" maxlength="60" placeholder="例如：南京、江宁" autocomplete="off"/><button type="submit" :disabled="searching||cityQuery.length<2">{{ searching?'搜索中':'搜索' }}</button></div></form>
      <p v-if="cityError" class="weather-inline-message" role="status">{{ cityError }}</p>
      <ul v-if="cities.length" class="weather-city-results"><li v-for="city in cities" :key="city.id"><button type="button" @click="chooseCity(city)"><strong>{{ city.displayName }}</strong><span>{{ city.place }}</span></button></li></ul>
      <button v-if="manualCity" type="button" class="weather-text-action" @click="resetCity">恢复 IP 估算城市</button>
      <p class="weather-search-note">仅搜索地区名称，不使用设备定位。地区数据：<a href="https://www.geonames.org/" target="_blank" rel="noopener noreferrer">GeoNames</a>。</p>
    </div>
    <div v-if="weather" class="weather-content" :aria-busy="loading">
      <div class="weather-now"><WeatherSymbol :kind="weather.icon"/><strong>{{ weather.temperature }}<span>°</span></strong></div>
      <p class="weather-condition">{{ weather.description }}<span v-if="weather.feels!==null"> · 体感 {{ weather.feels }}°</span></p>
      <p class="weather-extremes"><span>最高 {{ format(weather.high) }}°</span><span>/</span><span>最低 {{ format(weather.low) }}°</span></p>
      <div v-if="weather.days.length" class="weather-days"><div v-for="day in weather.days" :key="day.date"><time :datetime="day.date">{{ weekday(day.date) }}</time><WeatherSymbol :kind="day.icon"/><span>{{ day.low }}° / {{ day.high }}°</span></div></div>
      <p v-if="error" class="weather-inline-message" role="status">{{ error }}</p>
      <button type="button" class="weather-details-toggle" :aria-expanded="expanded" aria-controls="home-weather-details" @click="expanded=!expanded"><AppIcon name="chevron" :class="{expanded}"/>{{ expanded?'收起详情':'展开详情' }}</button>
      <div v-if="expanded" id="home-weather-details" class="weather-details">
        <dl>
          <div><dt><span aria-hidden="true">🔭</span>能见度</dt><dd>{{ weather.visibility===null?'—':format(weather.visibility/1000,1)+' km' }}<meter v-if="weather.visibility!==null" min="0" max="20000" :value="weather.visibility" aria-label="能见度，单位米"/></dd></div>
          <div><dt><span aria-hidden="true">☁️</span>云量</dt><dd>{{ format(weather.cloud) }}%<meter v-if="weather.cloud!==null" min="0" max="100" :value="weather.cloud" aria-label="云量百分比"/></dd></div>
          <div><dt><span aria-hidden="true">☀️</span>紫外线</dt><dd>指数 {{ format(weather.uv,1) }}<span v-if="weather.uv!==null" class="weather-badge" :class="uvLevel.tone">{{ uvLevel.text }}</span></dd></div>
          <div><dt><span aria-hidden="true">🍃</span>空气质量</dt><dd>{{ air?.aqi===null||!air?'—':'AQI '+Math.round(air.aqi) }}<span v-if="air?.aqi!==null&&air" class="weather-badge" :class="airLevel.tone">{{ airLevel.text }}</span></dd></div>
          <div><dt><span aria-hidden="true">🌡️</span>气压</dt><dd>{{ format(weather.pressure) }} hPa</dd></div>
          <div><dt><span aria-hidden="true">🌤️</span>体感温度</dt><dd>{{ format(weather.feels) }}°</dd></div>
          <div><dt><span aria-hidden="true">🌧️</span>降水量</dt><dd>{{ format(weather.precipitation,1) }} mm</dd></div>
          <div><dt><span aria-hidden="true">💧</span>相对湿度</dt><dd>{{ format(weather.humidity) }}%</dd></div>
          <div v-if="air?.pollutants.length" class="weather-pollutants"><dt><span aria-hidden="true">🧪</span>污染物</dt><dd><span v-for="item in air.pollutants" :key="item.name">{{ item.name }} {{ format(item.value,1) }}</span></dd></div>
        </dl>
        <p class="weather-data-note">空气质量为美标 AQI，污染物浓度单位 μg/m³。空气数据由 <a href="https://ads.atmosphere.copernicus.eu/" target="_blank" rel="noopener noreferrer">CAMS</a> 经 Open-Meteo 提供。天气与空气质量为模型数据，仅供参考。</p>
        <p v-if="airError" class="weather-inline-message" role="status">{{ airError }}</p>
      </div>
    </div>
    <div v-else class="weather-state" role="status"><span class="weather-state-icon" aria-hidden="true"><AppIcon name="sun"/></span><p>{{ loading?'正在获取天气…':locationLoading?'正在估算城市…':error||'滚动到这里后加载天气' }}</p><button v-if="!loading&&!locationLoading&&active" class="weather-text-action" type="button" @click="refresh">重新加载</button></div>
    <footer class="weather-footer"><span>{{ loading&&weather?'正在刷新…':weather?updatedLabel:'尚未更新' }}</span><a href="https://open-meteo.com/" target="_blank" rel="noopener noreferrer">Open-Meteo ↗</a></footer>
  </section>
</template>
<script setup>
import {computed,nextTick,onBeforeUnmount,onMounted,ref,watch} from 'vue'
import AppIcon from './AppIcon.vue'
import WeatherSymbol from './WeatherSymbol.vue'
import {visitorWeather,visitorAir,searchWeatherCities} from '../utils/visitorWeather'
const props=defineProps({location:{type:Object,default:null},locationLoading:Boolean})
const emit=defineEmits(['retry-location'])
const card=ref(null),cityInput=ref(null),active=ref(false),weather=ref(null),air=ref(null),loading=ref(false),error=ref(''),airError=ref(''),expanded=ref(false),manualCity=ref(null),cityEditor=ref(false),cityQuery=ref(''),cities=ref([]),searching=ref(false),cityError=ref(''),now=ref(Date.now())
const target=computed(()=>manualCity.value||props.location)
const targetKey=computed(()=>target.value?[target.value.latitude,target.value.longitude,target.value.displayName].join('|'):'')
const updatedLabel=computed(()=>{const minutes=Math.max(0,Math.floor((now.value-(weather.value?.at||now.value))/60000));return minutes<1?'刚刚更新':minutes+' 分钟前更新'})
const uvLevel=computed(()=>{const v=weather.value?.uv;return v<3?{text:'低',tone:'good'}:v<6?{text:'中等',tone:'fair'}:v<8?{text:'高',tone:'poor'}:{text:'很高',tone:'poor'}})
const airLevel=computed(()=>{const v=air.value?.aqi;return v<=50?{text:'良好',tone:'good'}:v<=100?{text:'中等',tone:'fair'}:v<=150?{text:'敏感人群不健康',tone:'poor'}:v<=200?{text:'不健康',tone:'poor'}:v<=300?{text:'很不健康',tone:'poor'}:{text:'危险',tone:'poor'}})
let controller,searchController,observer,timer,disposed=false,lastKey=''
function format(value,precision=0){return typeof value==='number'&&Number.isFinite(value)?Number(value.toFixed(precision)).toString():'—'}
function weekday(value){return new Date(value+'T12:00:00Z').toLocaleDateString('zh-CN',{weekday:'short',timeZone:'UTC'})}
async function load(force=false){
  if(disposed||document.hidden||!active.value&&!force||props.locationLoading&&!manualCity.value)return
  const point=target.value,key=targetKey.value
  if(!force&&loading.value&&key===lastKey)return
  if(!point||typeof point.latitude!=='number'||typeof point.longitude!=='number'){controller?.abort();loading.value=false;weather.value=null;air.value=null;error.value='未能确认城市，请切换城市或重新加载。';return}
  if(!force&&key===lastKey&&weather.value&&Date.now()-weather.value.at<600000)return
  controller?.abort();const current=controller=new AbortController();loading.value=true;error.value='';airError.value=''
  if(key!==lastKey){weather.value=null;air.value=null}lastKey=key
  // Air quality must not delay or suppress the forecast.
  visitorAir(point,current.signal).then(value=>{if(!current.signal.aborted&&!disposed)air.value=value}).catch(()=>{if(!current.signal.aborted&&!disposed)airError.value='空气质量暂不可用，天气仍可查看。'})
  try{const value=await visitorWeather(point,current.signal);if(!current.signal.aborted&&!disposed){weather.value=value;now.value=Date.now()}}
  catch{if(!current.signal.aborted&&!disposed)error.value=weather.value?'刷新失败，保留上次天气。':'天气暂不可用，请稍后重试或切换城市。'}
  finally{if(controller===current&&!disposed)loading.value=false}
}
function refresh(){if(typeof target.value?.latitude!=='number'||typeof target.value?.longitude!=='number'){emit('retry-location');return}load(true)}
async function toggleCity(){cityEditor.value=!cityEditor.value;if(cityEditor.value){await nextTick();cityInput.value?.focus()}else{searchController?.abort();searching.value=false}}
async function search(){
  if(cityQuery.value.length<2||searching.value)return
  searchController?.abort();const current=searchController=new AbortController();searching.value=true;cityError.value='';cities.value=[]
  try{const values=await searchWeatherCities(cityQuery.value,current.signal);if(!current.signal.aborted&&!disposed){cities.value=values;if(!values.length)cityError.value='没有找到匹配地区，请尝试附近城市。'}}
  catch{if(!current.signal.aborted&&!disposed)cityError.value='城市搜索暂不可用，请稍后重试。'}
  finally{if(searchController===current&&!disposed)searching.value=false}
}
function chooseCity(city){searchController?.abort();manualCity.value=city;cityEditor.value=false;cities.value=[];cityError.value=''}
function resetCity(){manualCity.value=null;cityEditor.value=false;cityError.value=''}
function visibility(){if(document.hidden){clearTimeout(timer);return}now.value=Date.now();if(active.value)load();schedule()}
function schedule(){clearTimeout(timer);if(disposed||document.hidden)return;timer=setTimeout(()=>{now.value=Date.now();if(active.value)load();schedule()},60000)}
watch(targetKey,()=>{controller?.abort();loading.value=false;if(targetKey.value!==lastKey){weather.value=null;air.value=null;error.value=''}if(active.value)load()})
watch(()=>props.locationLoading,()=>{if(active.value)load()})
watch(cityQuery,()=>{searchController?.abort();searching.value=false;cities.value=[];cityError.value=''})
onMounted(()=>{if('IntersectionObserver' in window){observer=new IntersectionObserver(entries=>{active.value=entries.some(entry=>entry.isIntersecting);if(active.value)load()},{rootMargin:'180px'});observer.observe(card.value)}else{active.value=true;load()}document.addEventListener('visibilitychange',visibility);schedule()})
onBeforeUnmount(()=>{disposed=true;controller?.abort();searchController?.abort();observer?.disconnect();clearTimeout(timer);document.removeEventListener('visibilitychange',visibility)})
</script>
<style scoped>
.home-weather{width:100%;max-width:410px;margin:0 auto;background:var(--lab-card-raised);border:1px solid var(--lab-border);border-radius:24px;padding:24px 25px 18px;color:var(--lab-text);box-shadow:0 14px 40px -32px #0004;text-align:left}.weather-heading{display:flex;align-items:center;justify-content:space-between;gap:14px}.weather-heading h2{display:flex;align-items:center;gap:12px;font-size:21px;font-weight:650;line-height:1.4;margin:0}.weather-heading h2:before{content:'';width:4px;height:21px;border-radius:5px;background:var(--lab-accent)}.weather-refresh{width:40px;height:40px;display:grid;place-items:center;border:0;border-radius:10px;background:transparent;color:var(--lab-muted);cursor:pointer}.weather-refresh svg{width:16px;height:16px}.weather-refresh:hover{color:var(--lab-accent);background:var(--lab-bg)}.weather-refresh:disabled{opacity:.4;cursor:wait}.weather-place{display:flex;align-items:center;justify-content:center;flex-wrap:wrap;gap:5px 10px;margin-top:18px}.weather-place h3{margin:0;font-size:18px;font-weight:600;overflow-wrap:anywhere}.weather-city-toggle,.weather-text-action{border:0;background:transparent;color:var(--lab-accent);font:inherit;font-size:11px;min-height:36px;padding:5px 3px;cursor:pointer}.weather-location-note{font-size:10px;color:var(--lab-muted);text-align:center;margin:2px 0 0}.weather-now{display:flex;align-items:center;justify-content:center;gap:14px;margin-top:18px}.weather-now>svg{width:64px;height:64px}.weather-now strong{font-size:52px;line-height:1.2;font-weight:600;font-variant-numeric:tabular-nums;letter-spacing:-.06em}.weather-now strong span{font-weight:450}.weather-condition{text-align:center;font-size:14px;font-weight:550;margin:9px 0 0}.weather-extremes{display:flex;justify-content:center;gap:6px;margin:8px 0 0;color:var(--lab-muted);font-size:12px}.weather-days{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;border-top:1px solid var(--lab-border);margin-top:22px;padding-top:17px}.weather-days>div{display:flex;flex-direction:column;align-items:center;gap:9px;min-width:0}.weather-days time{font-size:12px;color:var(--lab-muted)}.weather-days svg{width:35px;height:35px}.weather-days>div>span{font-size:12px;font-weight:550;white-space:nowrap;font-variant-numeric:tabular-nums}.weather-details-toggle{display:flex;align-items:center;justify-content:center;gap:7px;width:100%;min-height:44px;margin-top:16px;border:0;background:transparent;color:var(--lab-accent);font:inherit;font-size:12px;cursor:pointer}.weather-details-toggle svg{width:12px;height:12px;transform:rotate(90deg);transition:transform .2s ease}.weather-details-toggle svg.expanded{transform:rotate(-90deg)}.weather-details{border-top:1px solid var(--lab-border);padding-top:10px;margin-top:7px}.weather-details dl{margin:0}.weather-details dl>div{display:grid;grid-template-columns:106px minmax(0,1fr);gap:8px;padding:11px 0;align-items:center}.weather-details dt{display:flex;align-items:center;gap:9px;color:var(--lab-muted);font-size:12px}.weather-details dt>span{font-size:16px;width:21px;text-align:center}.weather-details dd{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:0;font-size:13px;font-weight:550;font-variant-numeric:tabular-nums;min-width:0}.weather-details meter{min-width:40px;max-width:95px;flex:1;height:6px;appearance:none;border-radius:6px;border:0;background:var(--lab-border)}.weather-details meter::-webkit-meter-bar{background:var(--lab-border);border:0;border-radius:6px}.weather-details meter::-webkit-meter-optimum-value{background:var(--lab-accent);border-radius:6px}.weather-details meter::-moz-meter-bar{background:var(--lab-accent);border-radius:6px}.weather-badge{font-size:10px;font-weight:500;padding:3px 7px;border-radius:20px;line-height:1.5;overflow-wrap:anywhere}.weather-badge.good{background:#16a2751a;color:var(--lab-accent)}.weather-badge.fair{background:#d19e1520;color:var(--lab-text)}.weather-badge.poor{background:#d45b3918;color:var(--lab-text)}.weather-pollutants dd>span{font-size:10px;background:var(--lab-bg);border:1px solid var(--lab-border);padding:4px 6px;border-radius:5px;white-space:nowrap}.weather-data-note,.weather-search-note{font-size:10px;line-height:1.8;color:var(--lab-muted);margin:10px 0 0}.weather-footer{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-top:17px;padding-top:13px;border-top:1px solid var(--lab-border);font-size:10px;color:var(--lab-muted)}.weather-footer a{color:inherit;text-decoration:none}.weather-footer a:hover{color:var(--lab-accent)}.weather-state{text-align:center;min-height:195px;padding:28px 8px 15px;display:flex;align-items:center;justify-content:center;flex-direction:column;color:var(--lab-muted)}.weather-state-icon svg{width:35px;height:35px;margin-bottom:12px;opacity:.5}.weather-state p{font-size:12px;line-height:1.8;margin:0}.weather-inline-message{font-size:11px;line-height:1.8;color:var(--lab-muted);margin:10px 0 0;text-align:center}.weather-city-editor{padding:13px;margin-top:14px;background:var(--lab-bg);border:1px solid var(--lab-border);border-radius:12px}.weather-city-editor label{display:block;font-size:12px;color:var(--lab-muted);margin-bottom:8px}.city-search-row{display:flex;gap:6px}.city-search-row input{min-width:0;flex:1;border:1px solid var(--lab-border);border-radius:8px;background:var(--lab-card);color:var(--lab-text);padding:8px 10px;font:inherit;font-size:12px}.city-search-row button{min-height:40px;padding:6px 10px;border:1px solid var(--lab-border);border-radius:8px;background:var(--lab-card);color:var(--lab-accent);font:inherit;font-size:12px;cursor:pointer}.city-search-row button:disabled{opacity:.5;cursor:default}.weather-city-results{list-style:none;padding:0;margin:10px 0 0;max-height:240px;overflow:auto}.weather-city-results button{width:100%;padding:10px 4px;min-height:44px;text-align:left;border:0;border-top:1px solid var(--lab-border);background:transparent;color:var(--lab-text);font:inherit;cursor:pointer}.weather-city-results strong{display:block;font-size:12px}.weather-city-results span{display:block;font-size:10px;color:var(--lab-muted);margin-top:3px;overflow-wrap:anywhere}.home-weather button:focus-visible,.home-weather a:focus-visible,.home-weather input:focus-visible{outline:2px solid var(--lab-accent);outline-offset:2px}
@media(max-width:520px){.home-weather{padding:20px 19px 16px;border-radius:20px}.weather-heading h2{font-size:19px}.weather-now strong{font-size:48px}.weather-details dl>div{grid-template-columns:98px minmax(0,1fr)}.weather-details dd{font-size:12px;gap:6px}.weather-days>div>span{font-size:11px}.weather-refresh,.weather-city-toggle,.weather-text-action,.city-search-row button{min-height:44px}.weather-city-toggle{padding:5px}.weather-place{margin-top:12px}}
@media(prefers-reduced-motion:reduce){.weather-details-toggle svg{transition:none}}
</style>

<style scoped>
.home-weather{scroll-margin-top:116px}.weather-condition{font-size:15px}.weather-extremes{font-size:13px}.weather-days time{font-size:13px}.weather-days>div>span{font-size:13px}.weather-details dt{font-size:13px}.weather-details dd{font-size:14px}.weather-data-note a,.weather-search-note a{color:inherit;text-underline-offset:2px}@media(max-width:520px){.weather-details dd{font-size:13px}.weather-days>div>span{font-size:12px}}
</style>
