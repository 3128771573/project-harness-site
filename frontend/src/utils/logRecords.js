import { fmtDateTime } from './format.js'

const actions = {
  'user.create':'创建账号', 'user.status':'账号状态', 'user.role':'修改角色',
  'user.role.denied':'权限拒绝', 'user.sessions.revoke':'撤销用户会话',
  'user.password.reset':'重置密码', 'settings.update':'站点设置',
  'settings.police_record.update':'公安备案设置', 'appearance.update':'外观设置',
  'appearance.background.upload':'上传背景', 'features.public_interactions.update':'公开功能设置',
  'session.login':'账号登录', 'session.revoke':'撤销会话', 'session.revoke_all':'撤销全部会话',
  'session.network_changed':'网络变化', 'security.preference':'登录策略',
  'security.reauth_failed':'安全验证失败', 'security.password_changed':'修改密码',
}
const groups = { order:'订单', record:'记录', announcement:'公告', maintenance:'维护',
  project:'作品', token:'令牌', user:'用户', settings:'设置', appearance:'外观', session:'会话', security:'安全' }
const verbs = {create:'创建',update:'更新',delete:'删除',revoke:'撤销',upload:'上传',export:'导出',archive:'归档',restore:'恢复',finish:'结束'}
export function actionLabel(action = '') {
  if (actions[action]) return actions[action]
  const parts = action.split('.')
  return groups[parts[0]] && verbs[parts.at(-1)] ? verbs[parts.at(-1)] + groups[parts[0]] : action || '未标注操作'
}
export function recordSuccess(row, mode) {
  return mode === 'visits' ? row.status_code != null && row.status_code < 400 : row.success === true
}
export function recordSummary(row, mode) {
  if (mode === 'visits') return row.path || '未记录路径'
  if (mode === 'login') return row.reason || (row.success ? '登录验证通过' : '登录未通过')
  try { if (row.detail && typeof JSON.parse(row.detail) === 'object') return '结构化变更记录 · 查看详情' } catch {}
  return row.detail || '未填写补充详情'
}
export function csvCell(value) {
  let text = value == null ? '' : String(value)
  // CSV quoting alone does not prevent spreadsheet formula execution.
  if (/^[\s\u0000-\u001f]*[=+\-@]/.test(text) || /^[\t\r\n]/.test(text)) text = "'" + text
  return '"' + text.replaceAll('"', '""') + '"'
}
export const fields = {
  visits: [['created_time','时间（北京时间）'],['host','子域名（主站记录为空）'],['ip','IP'],['method','类型/方法'],['kind','HTTP分类'],['path','路径'],['status_code','状态码'],['username','用户'],['uid','用户标识'],['device','设备'],['user_agent','浏览器标识（子站）'],['referer','来源'],['id','记录标识']],
  audit: [['created_time','时间（北京时间）'],['actor_name','操作人'],['action','操作代码'],['resource','资源'],['success','成功'],['ip','IP'],['detail','完整详情'],['id','记录标识']],
  login: [['created_time','时间（北京时间）'],['email','账号'],['uid','用户标识'],['success','成功'],['ip','IP'],['device','设备'],['reason','原因'],['id','记录标识']],
}
export function recordsCsv(rows, mode) {
  const columns = fields[mode]
  return '\ufeff' + [columns.map(([,label]) => csvCell(label)).join(','), ...rows.map(row => columns.map(([key]) => csvCell(key === 'created_time' ? fmtDateTime(row[key]) : row[key])).join(','))].join('\r\n')
}
