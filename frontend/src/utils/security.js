export const securityTime=value=>value?new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',dateStyle:'medium',timeStyle:'medium',hour12:false}).format(new Date(/[zZ]|[+-]\d\d:\d\d$/.test(value)?value:value+'Z')):'未知'
export const eventNames={'session.login':'账号登录','session.revoke':'会话下线','session.revoke_all':'退出所有会话','session.network_changed':'会话网络变化','security.preference':'登录策略修改','security.reauth_failed':'敏感操作验证失败','security.password_changed':'密码修改'}
export const riskNames={device_changed:'设备或浏览器变化',region_changed:'登录地区变化',network_changed:'网络变化'}
export function riskLabel(session){const r=session?.risk?.reasons||[];return r.includes('region_changed')?'地区变化':r.includes('device_changed')?'设备变化':r.includes('network_changed')?'网络变化':''}
