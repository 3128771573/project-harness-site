<template>
  <div class="public-page">
    <main id="main-content" class="public-section policy-page about-page">
      <header class="policy-intro"><h1>关于这个网站</h1><p>本页介绍公开内容、账号使用、数据设置与联系渠道。</p><span class="policy-date">个人维护 · 更新于 2026 年 10 月 24 日</span></header>
      <div class="policy-highlights"><div><h2>直接浏览</h2><p>首页与公开作品无需账号。</p></div><div v-if="site.public_interactions_enabled"><h2>本机交互</h2><p>画画、试一段旋律、观察引力或漫游风景。声音只会在主动播放后开启。</p></div><div><h2>外观与预览</h2><p>支持明暗主题与减少动态效果。外观偏好保存在当前浏览器。</p></div></div>
      <section v-if="site.public_interactions_enabled" id="use" class="policy-block"><span class="policy-number">01</span><h2>交互展示</h2><p>展示中的笔迹、旋律与参数在本机处理；导出与复制分享由你决定。分享参数可能包含输入内容，请勿放入敏感信息。鹈鹕与黑洞在独立页面打开，黑洞需要设备支持 WebGL；无法播放时仍可浏览静态预览。</p><p>预览同一时间只运行一份，离开卡片、切换页面或卡片离开可见区域时停止。开启系统“减少动态效果”或浏览器节省流量时，不自动播放实际场景预览，仍可主动点按。较旧设备可以使用静态展示。</p></section>
      <section class="policy-block"><span class="policy-number">02</span><h2>个人空间与账号</h2><p>账号仅由管理员创建，不开放自助注册。已有账号可进入个人空间，修改资料、密码，在登录安全中选择是否只允许一个会话，核查设备与大致地区并退出不再使用的会话。需要协助、重置密码或注销账号时，请通过下方邮箱联系；请勿发送密码或登录令牌。</p></section>
      <section class="policy-block"><span class="policy-number">03</span><h2>数据与隐私设置</h2><p>必要安全日志与可选页面分析分开处理。可选页面分析默认关闭，可以在隐私说明中主动开启或随时关闭，不影响正常浏览。应用日志的字段与服务器有效留存期限、账号与头像的公开范围，以及删除申请方式，均在隐私说明中列出。</p><router-link class="policy-inline-link" to="/privacy#choices">阅读隐私说明与设置 →</router-link></section>
      <section class="policy-block"><span class="policy-number">04</span><h2>内容、版权与外部链接</h2><p>公开作品与页面内容由站点维护者整理发布。转载或使用具体作品时，请遵守该作品标明的许可证与署名要求；未标明许可的内容，不代表可任意转载。你创作的内容涉及他人素材时，也应尊重原作者权利。</p><p>站点目前不提供公开评论、文件托管或投稿入口。请勿通过账号、头像或其他入口提交违法、侵权或与使用无关的敏感内容。发现内容问题、安全漏洞或侵权线索，可邮件提供页面地址、问题描述及必要的权属依据，运营者会核查处理。</p><p>第三方源码或演示链接由作品发布者填写；点击后会离开本站。</p></section>
      <section class="policy-block"><span class="policy-number">05</span><h2>反馈与联系</h2><p>欢迎报告无法点击、画面异常、手机排版或隐私问题。说明出问题的页面、设备与复现步骤即可，截图前请遮住私人信息。</p><ContactLinks /></section>
      <section class="policy-block"><span class="policy-number">06</span><h2>维护与运行状态</h2><p>维护期间会说明原因与预计结束时间；到期后由服务器确认恢复。指定账号的访问限制只对该账号生效，可通过联系邮箱申请核查。运行状态页公开展示内部检查与维护进度，未采样时段不会当作正常，连续运行时长仅从当前应用进程启动计算。</p><a class="policy-inline-link" href="https://status.platformharness.ltd/">查看运行状态 →</a></section>
      <section v-if="site.public_interactions_enabled" class="policy-block"><span class="policy-number">07</span><h2>信息查询工具</h2><p>使用管理人员提供的编号、手机号后四位与图形验证码，查看对应的授权记录。预填链接只省去输入编号；专用链接在有效期内可重复使用，请勿提供给无关人员。</p><p>内容由管理人员录入。若需核对或更正，请通过原沟通渠道联系。链接失效后，可以使用常规表单查询。数据处理范围与确认操作说明见隐私说明。</p><router-link class="policy-inline-link" to="/lookup">打开信息查询 →</router-link></section>
      <div class="policy-end"><router-link to="/">← 返回首页</router-link><router-link v-if="site.public_interactions_enabled" to="/demo">浏览展示 →</router-link></div>
    </main>
  </div>
</template>
<script setup>
import { useSiteStore } from '../stores/site'
const site = useSiteStore()
import ContactLinks from '../components/ContactLinks.vue'
</script>
<style scoped src="../assets/public.css"></style>
<style scoped src="../assets/policy.css"></style>
<style scoped>
.about-page{max-width:1020px}.policy-intro h1{margin-top:0}.policy-highlights h2{margin-top:0}.policy-number{letter-spacing:0}.policy-inline-link{display:inline-block;margin-top:18px;font-size:13px}
</style>
