// Public page identity only. Metadata never grants access or changes feature switches.
const origin='https://platformharness.ltd'
const homeDescription=name=>`${name} 的个人网站，分享个人作品、技术实践与日常记录。浏览作品展示，了解网站说明，并通过 GitHub 或邮件交流。`
const pages={
  '/':{title:'个人作品与技术记录',home:true},
  '/projects':{title:'作品',description:'浏览个人创作与开发作品，了解作品介绍、实现过程与相关链接。'},
  '/code':{title:'代码库',description:'浏览公开代码片段与多文件项目，复制源码、下载版本，按照新手指南在本地运行。'},
  '/practice/marx':{title:'马原刷题',standalone:true,description:'马克思主义基本原理课程题库，提供章节练习、每日复习、错题本及抽题模拟。'},
  '/docs':{title:'网站说明',description:'了解网站的浏览方式、账号使用、联系渠道与使用说明。'},
  '/privacy':{title:'隐私说明',description:'了解本站的数据处理、本地存储、日志留存、可选定位与隐私设置。'},
  '/status':{title:'运行状态',description:'查看本站公开的服务运行情况、检查结果与维护信息。'},
}
let currentPath='/',brand='Harness'
function meta(attribute,key,value){
  let element=document.head.querySelector(`meta[${attribute}="${key}"]`)
  if(!element){element=document.createElement('meta');element.setAttribute(attribute,key);document.head.append(element)}
  element.setAttribute('content',value)
}
export function updatePageMetadata(path=currentPath,siteName=brand){
  currentPath=path
  brand=typeof siteName==='string'&&siteName.trim()?siteName.trim().slice(0,80):'Harness'
  const normalized=path.replace(/\/+$/,'')||'/',page=pages[normalized]
  const project=/^\/(projects|code)\/[^/]+$/.test(normalized)
  const privateTitle=({'/login':'账号登录','/dashboard':'个人空间','/settings':'个人设置','/account/security':'账号安全'})[normalized]||(/^\/admin(?:\/|$)/.test(normalized)?'网站管理':/^\/records(?:\/|$)/.test(normalized)?'订单工作台':/^\/lookup(?:\/|$)/.test(normalized)?'信息查询':/^\/demo(?:\/|$)/.test(normalized)?'交互展示':null)
  const title=page?.standalone?page.title:page?.home?`${brand}｜${page.title}`:`${page?.title||(project?(normalized.startsWith('/code/')?'代码详情':'作品详情'):privateTitle||'页面未找到')}｜${brand}`
  const description=page?.home?homeDescription(brand):page?.description||(project?(normalized.startsWith('/code/')?'浏览公开源码、版本下载及本地运行指南。':'查看已公开作品的介绍、实现过程与相关链接。'):privateTitle?'个人账号与管理功能，访问范围受本站权限和功能设置控制。':'当前地址没有对应页面，请返回首页浏览公开内容。')
  const indexable=!!page||project
  document.title=title
  meta('name','description',description)
  meta('name','robots',indexable?'index, follow':'noindex, nofollow')
  meta('property','og:site_name',page?.standalone?page.title:brand);meta('property','og:title',title);meta('property','og:description',description)
  meta('name','twitter:title',title);meta('name','twitter:description',description)
  let canonical=document.head.querySelector('link[rel="canonical"]')
  if(indexable){
    if(!canonical){canonical=document.createElement('link');canonical.rel='canonical';document.head.append(canonical)}
    // Use the public origin; never copy query strings, fragments or preview hostnames.
    canonical.href=origin+normalized;meta('property','og:url',origin+normalized)
  }else{canonical?.remove();document.head.querySelector('meta[property="og:url"]')?.remove()}
  const identity=document.getElementById('site-identity')
  if(identity)identity.textContent=JSON.stringify({'@context':'https://schema.org','@type':'WebSite',name:brand,alternateName:'Platform Harness',url:origin+'/',inLanguage:'zh-CN'})
}
