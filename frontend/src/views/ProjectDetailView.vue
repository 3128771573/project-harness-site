<template>
  <div class="public-page">
    <main id="main-content" class="public-section project-detail">
      <router-link class="project-back" to="/projects">← 全部作品</router-link>

      <p v-if="loading" class="state-line">正在加载作品…</p>
      <div v-else-if="error" class="notice-card">
        <p role="alert">{{ error }}</p>
        <button class="public-btn outline" @click="load">重新加载</button>
        <router-link class="public-btn outline" to="/projects">回到作品列表</router-link>
      </div>

      <template v-else-if="project">
        <header class="project-detail-head">
          <div class="project-detail-meta">
            <span v-if="project.pinned" class="pin">置顶</span>
            <time v-if="project.published_at" :datetime="project.published_at">发布于 {{ fmtDate(project.published_at) }}</time>
            <span v-if="project.updated_at">更新于 {{ fmtDate(project.updated_at) }}</span>
          </div>
          <h1>{{ project.title }}</h1>
          <p class="lead">{{ project.summary }}</p>
          <div v-if="project.tech_stack?.length" class="tag-row">
            <span v-for="tag in project.tech_stack" :key="tag">{{ tag }}</span>
          </div>
        </header>

        <figure v-if="project.cover_path" class="project-detail-cover">
          <img :src="project.cover_path" :alt="project.title" />
        </figure>

        <div class="project-body-text">
          <p v-for="(paragraph, index) in paragraphs" :key="index">{{ paragraph }}</p>
        </div>

        <div v-if="project.source_url || project.demo_url" class="project-links">
          <a v-if="project.demo_url" class="public-btn primary" :href="project.demo_url" target="_blank" rel="noopener noreferrer nofollow">在线预览 ↗</a>
          <a v-if="project.source_url" class="public-btn outline" :href="project.source_url" target="_blank" rel="noopener noreferrer nofollow">查看源码 ↗</a>
        </div>
      </template>
    </main>
  </div>
</template>

<script setup>
import { computed, onMounted, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { fmtDate } from '../utils/format'

const route = useRoute()
const project = ref(null)
const loading = ref(true)
const error = ref('')
const paragraphs = computed(() => (project.value?.body || '').split(/\n{2,}/).map((t) => t.trim()).filter(Boolean))

let controller = null

async function load() {
  controller?.abort()
  const request = new AbortController()
  controller = request
  const slug = String(route.params.slug || '')
  loading.value = true
  error.value = ''
  project.value = null
  try {
    const response = await fetch(`/api/v1/content/projects/${encodeURIComponent(slug)}`, { signal: request.signal, cache:'no-store' })
    if (controller !== request) return
    if (response.status === 404) {
      error.value = '作品不存在或尚未公开。'
      return
    }
    if (!response.ok) throw new Error('加载失败')
    const data = await response.json()
    if (controller === request) project.value = data
  } catch {
    if (controller === request && !request.signal.aborted) error.value = '作品加载失败，请稍后再试。'
  } finally {
    if (controller === request) loading.value = false
  }
}

onMounted(load)
onBeforeUnmount(() => { controller?.abort(); controller = null })
watch(() => route.params.slug, (next, previous) => {
  if (next !== previous) load()
})
</script>

<style scoped src="../assets/public.css"></style>
<style scoped src="../assets/projects.css"></style>
