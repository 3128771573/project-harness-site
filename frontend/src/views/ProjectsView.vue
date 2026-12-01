<template>
  <div class="public-page">
    <main id="main-content" class="public-section projects-section">
      <header class="page-intro">
        <h1>个人作品</h1>
        <p>项目介绍、实现过程与技术说明。</p>
      </header>

      <p v-if="error" class="state-line" role="alert">{{ error }}<button class="public-btn outline" @click="load(requestedPage)">重试</button></p>
      <p v-else-if="loading" class="state-line">正在加载作品…</p>

      <div v-else-if="!items.length" class="empty-card">
        <h2>还没有发布的作品</h2>
        <p>后续发布的项目将在这里展示。</p>
        <router-link class="public-btn outline" to="/docs">网站说明</router-link>
      </div>

      <div v-else class="project-grid">
        <router-link v-for="item in items" :key="item.slug" class="project-card" :to="`/projects/${item.slug}`">
          <div class="project-cover">
            <img v-if="item.cover_path" :src="item.cover_path" :alt="item.title" loading="lazy" />
            <span v-else aria-hidden="true">{{ initials(item.title) }}</span>
          </div>
          <div class="project-body">
            <div class="project-meta">
              <span v-if="item.pinned" class="pin">置顶</span>
              <time v-if="item.published_at" :datetime="item.published_at">{{ fmtDate(item.published_at) }}</time>
            </div>
            <h2>{{ item.title }}</h2>
            <p>{{ item.summary }}</p>
            <div v-if="item.tech_stack?.length" class="tag-row">
              <span v-for="tag in item.tech_stack" :key="tag">{{ tag }}</span>
            </div>
          </div>
        </router-link>
      </div>

      <nav v-if="totalPages > 1" class="pager-row" aria-label="作品分页">
        <button class="public-btn outline" :disabled="loading || page <= 1" @click="load(page - 1)">上一页</button>
        <span>第 {{ page }} / {{ totalPages }} 页</span>
        <button class="public-btn outline" :disabled="loading || page >= totalPages" @click="load(page + 1)">下一页</button>
      </nav>
    </main>
  </div>
</template>

<script setup>
import { computed, onMounted, onBeforeUnmount, ref } from 'vue'
import { fmtDate } from '../utils/format'

const PAGE_SIZE = 9
const items = ref([])
const total = ref(0)
const page = ref(1)
const requestedPage = ref(1)
const loading = ref(true)
const error = ref('')
const totalPages = computed(() => Math.max(1, Math.ceil(total.value / PAGE_SIZE)))

let controller = null

function initials(title) {
  const text = (title || '').trim()
  return text ? text.slice(0, 2) : '作品'
}

async function load(target = 1) {
  controller?.abort()
  const request = new AbortController()
  controller = request
  const next = Math.max(1, Math.floor(target) || 1)
  requestedPage.value = next
  loading.value = true
  error.value = ''
  try {
    const response = await fetch(`/api/v1/content/projects?page=${next}&page_size=${PAGE_SIZE}`, { signal:request.signal, cache:'no-store' })
    if (!response.ok) throw new Error('加载失败')
    const data = await response.json()
    if (controller !== request) return
    items.value = data.items || []
    total.value = data.total || 0
    page.value = data.page || next
  } catch {
    if (controller === request && !request.signal.aborted) error.value = '作品加载失败，请稍后再试。'
  } finally {
    if (controller === request) loading.value = false
  }
}

onMounted(() => load(1))
onBeforeUnmount(() => { controller?.abort(); controller = null })
</script>

<style scoped src="../assets/public.css"></style>
<style scoped src="../assets/projects.css"></style>
