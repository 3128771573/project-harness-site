<template>
  <div class="public-page">
    <main id="main-content" class="public-section">
      <div class="notfound">
        <strong aria-hidden="true">404</strong>
        <h1>页面不存在</h1>
        <p>请检查网址，或返回首页继续浏览。</p>
        <div class="notfound-actions">
          <router-link class="public-btn primary" to="/">回到首页</router-link>
          <router-link class="public-btn outline" to="/projects">浏览作品</router-link>
        </div>
      </div>
    </main>
  </div>
</template>

<script setup>
</script>

<style scoped src="../assets/public.css"></style>
<style scoped src="../assets/projects.css"></style>
