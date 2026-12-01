// IP estimates and weather only. No device positioning, credentials or persistent storage.
export async function visitorJson(url,signal,timeout=5000){
  const controller=new AbortController(),abort=()=>controller.abort()
  signal.addEventListener('abort',abort,{once:true});if(signal.aborted)abort()
  const timer=setTimeout(abort,timeout)
  try{const response=await fetch(url,{signal:controller.signal,credentials:'omit',cache:'no-store',referrerPolicy:'no-referrer'});if(!response.ok)throw Error('Unavailable');return await response.json()}
  finally{clearTimeout(timer);signal.removeEventListener('abort',abort)}
}
const number=value=>typeof value==='number'&&Number.isFinite(value)?value:null
const words=items=>items.filter((v,i,a)=>typeof v==='string'&&v.trim()&&a.indexOf(v)===i).map(v=>v.trim().slice(0,50))
let cachedLocation=null,locationAt=0
function normalizeLocation(j){
  if(j.success===false)throw Error('Location unavailable')
  let country=j.country
  try{if(/^[A-Z]{2}$/.test(j.country_code))country=new Intl.DisplayNames(['zh-CN'],{type:'region'}).of(j.country_code)}catch{}
  const parts=words([country,j.region,j.city,j.district]),place=parts.join(' · ').slice(0,150)
  if(!place)throw Error('Region unavailable')
  const city=typeof j.city==='string'?j.city.trim().slice(0,50):'',district=typeof j.district==='string'?j.district.trim().slice(0,50):''
  const latitude=number(j.latitude),longitude=number(j.longitude),coordinates=!!(city||district)&&latitude!==null&&longitude!==null&&Math.abs(latitude)<=90&&Math.abs(longitude)<=180
  return {place,welcomePlace:parts.every(v=>/[\u3400-\u9fff]/.test(v))?parts.join(''):place,city,district,displayName:district||city||place,latitude:coordinates?latitude:null,longitude:coordinates?longitude:null}
}
export async function visitorLocation(signal,force=false){
  if(signal.aborted)throw Error('Cancelled')
  if(!force&&cachedLocation&&Date.now()-locationAt<600000)return cachedLocation
  const group=new AbortController(),abort=()=>group.abort(),coarse=[]
  signal.addEventListener('abort',abort,{once:true})
  try{
    // Bounded parallel requests avoid paying two sequential timeouts. Abort the loser.
    const tasks=['https://ipwho.is/?lang=zh-CN','https://api.ip.sb/geoip'].map(async url=>{
      const location=normalizeLocation(await visitorJson(url,group.signal,3200))
      if(!location.city&&!location.district){coarse.push(location);throw Error('Only broad region')}
      return location
    })
    let result
    try{result=await Promise.any(tasks)}catch{if(signal.aborted)throw Error('Cancelled');if(!coarse.length)throw Error('Location unavailable');result=coarse[0]}
    if(signal.aborted)throw Error('Cancelled')
    cachedLocation=result;locationAt=Date.now();return result
  }finally{group.abort();signal.removeEventListener('abort',abort)}
}
export function weatherForCode(code,isDay=true){
  const descriptions={0:'晴',1:'晴间多云',2:'多云',3:'阴',45:'雾',48:'雾凇',51:'毛毛雨',53:'毛毛雨',55:'毛毛雨',56:'冻雨',57:'冻雨',61:'小雨',63:'中雨',65:'大雨',66:'冻雨',67:'冻雨',71:'小雪',73:'中雪',75:'大雪',77:'米雪',80:'阵雨',81:'阵雨',82:'强阵雨',85:'阵雪',86:'强阵雪',95:'雷阵雨',96:'雷雨伴冰雹',99:'雷雨伴冰雹'}
  return {description:descriptions[code]||'天气参考',icon:code===0?(isDay?'sun':'moon'):code===1||code===2?'partly':code===45||code===48?'fog':code>=95?'thunder':code>=71&&code<=77||code===85||code===86?'snow':code>=51&&code<=82?'rain':'cloud'}
}
function coordinates(location){
  if(number(location?.latitude)===null||number(location?.longitude)===null||Math.abs(location.latitude)>90||Math.abs(location.longitude)>180)throw Error('No coordinates')
  return {latitude:location.latitude.toFixed(2),longitude:location.longitude.toFixed(2)}
}
export async function visitorWeather(location,signal){
  const query=new URLSearchParams({...coordinates(location),current:'temperature_2m,apparent_temperature,weather_code,is_day,cloud_cover,surface_pressure,precipitation,relative_humidity_2m',hourly:'visibility,uv_index',daily:'temperature_2m_max,temperature_2m_min,weather_code',timezone:'auto',forecast_days:'3'})
  const j=await visitorJson('https://api.open-meteo.com/v1/forecast?'+query,signal),c=j.current,d=j.daily||{},h=j.hourly||{}
  if(number(c?.temperature_2m)===null)throw Error('No weather')
  const hour=typeof c.time==='string'?c.time.slice(0,13):'',index=Array.isArray(h.time)?h.time.findIndex(t=>typeof t==='string'&&t.slice(0,13)===hour):-1
  const bound=value=>number(value)===null?null:Math.round(value)
  const days=Array.isArray(d.time)?d.time.slice(0,3).flatMap((date,i)=>/^\d{4}-\d{2}-\d{2}$/.test(date)&&number(d.temperature_2m_max?.[i])!==null&&number(d.temperature_2m_min?.[i])!==null?[{date,high:bound(d.temperature_2m_max[i]),low:bound(d.temperature_2m_min[i]),...weatherForCode(d.weather_code?.[i])}]:[]):[]
  return {temperature:Math.round(c.temperature_2m),feels:bound(c.apparent_temperature),high:bound(d.temperature_2m_max?.[0]),low:bound(d.temperature_2m_min?.[0]),...weatherForCode(c.weather_code,c.is_day!==0),cloud:number(c.cloud_cover),pressure:number(c.surface_pressure),precipitation:number(c.precipitation),humidity:number(c.relative_humidity_2m),visibility:index>=0?number(h.visibility?.[index]):null,uv:index>=0?number(h.uv_index?.[index]):null,days,at:Date.now()}
}
export async function visitorAir(location,signal){
  const query=new URLSearchParams({...coordinates(location),current:'us_aqi,pm2_5,pm10,nitrogen_dioxide,ozone,sulphur_dioxide',timezone:'auto'})
  const j=await visitorJson('https://air-quality-api.open-meteo.com/v1/air-quality?'+query,signal),c=j.current
  if(!c)throw Error('No air quality')
  return {aqi:number(c.us_aqi),pollutants:[['PM2.5',c.pm2_5],['PM10',c.pm10],['O₃',c.ozone],['NO₂',c.nitrogen_dioxide],['SO₂',c.sulphur_dioxide]].flatMap(([name,value])=>number(value)===null?[]:[{name,value}])}
}
export async function searchWeatherCities(query,signal){
  const params=new URLSearchParams({name:query,count:'6',language:'zh',format:'json'})
  const j=await visitorJson('https://geocoding-api.open-meteo.com/v1/search?'+params,signal)
  return (Array.isArray(j.results)?j.results:[]).filter(row=>typeof row.name==='string'&&number(row.latitude)!==null&&number(row.longitude)!==null&&Math.abs(row.latitude)<=90&&Math.abs(row.longitude)<=180).map(row=>({id:row.id||row.latitude+','+row.longitude,displayName:row.name.slice(0,60),place:words([row.country,row.admin1,row.admin2,row.name]).join(' · '),latitude:row.latitude,longitude:row.longitude,manual:true}))
}
