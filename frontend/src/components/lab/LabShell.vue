<template>
  <div class="lab-page" :data-experiment="experiment">
    <main class="lab-main">
      <div class="lab-top">
        <router-link to="/demo" class="lab-back">← 交互实验室</router-link>
        <span class="lab-kicker">{{ kicker }}</span>
      </div>

      <header class="lab-head">
        <div>
          <span class="lab-editorial-label">PLAY. EXPLORE. MAKE.</span>
          <h1>{{ title }}<span class="lab-title-index">{{ kicker.split(' · ')[0] }}</span></h1>
          <p>{{ hint }}</p>
        </div>
        <div class="lab-head-side"><slot name="head-actions" /></div>
      </header>

      <section
        ref="stageRef"
        class="lab-stage"
        :class="[stageClass, { 'is-fullscreen': fullscreen }]"
        :aria-label="stageLabel"
        tabindex="-1"
      >
        <div class="lab-canvas"><slot name="stage" /></div>
        <div class="lab-stage-overlay">
          <div class="lab-stage-row"><slot name="badges" /></div>
          <div class="lab-stage-row bottom">
            <slot name="overlay-left" />
            <button
              type="button"
              class="lab-btn small pointer-btn"
              @click="toggleFullscreen"
            >
              {{ fullscreen ? '退出全屏' : '全屏' }}
            </button>
          </div>
        </div>
      </section>
      <p v-if="fullscreenError" class="lab-inline-error">{{ fullscreenError }}</p>

      <div class="lab-control-deck"><span class="lab-control-label">操作台<span>CONTROLS</span></span><div class="lab-tools"><slot name="tools" /></div></div>

      <slot name="panel" />

      <details class="lab-more" :open="moreOpen" @toggle="onToggleMore">
        <summary>更多设置与玩法</summary>
        <div class="lab-more-body"><slot name="more" /></div>
      </details>

      <div class="lab-about"><slot name="about" /></div>
    </main>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'

const props = defineProps({
  kicker: { type: String, default: 'INTERACTIVE LAB' },
  title: { type: String, required: true },
  hint: { type: String, default: '' },
  stageLabel: { type: String, default: '实验舞台' },
  stageClass: { type: String, default: '' },
})

const stageRef = ref(null)
const experiment = computed(() => props.kicker.split(' · ')[1]?.toLowerCase() || 'lab')
const fullscreen = ref(false)
const fullscreenError = ref('')
const moreOpen = ref(false)

const emit = defineEmits(['more-toggle'])
const onToggleMore = (event) => {
  moreOpen.value = event.target.open
  emit('more-toggle', moreOpen.value)
}

const syncFullscreen = () => {
  fullscreen.value = Boolean(document.fullscreenElement && document.fullscreenElement === stageRef.value)
}

const toggleFullscreen = async () => {
  fullscreenError.value = ''
  try {
    if (document.fullscreenElement) {
      await document.exitFullscreen()
      return
    }
    if (!stageRef.value?.requestFullscreen) {
      fullscreenError.value = '当前浏览器不支持全屏，已保留页面内的大舞台。'
      return
    }
    await stageRef.value.requestFullscreen()
  } catch {
    fullscreenError.value = '进入全屏被浏览器拒绝，已保留页面内体验。'
  }
}

onMounted(() => document.addEventListener('fullscreenchange', syncFullscreen))
onBeforeUnmount(() => {
  document.removeEventListener('fullscreenchange', syncFullscreen)
  if (document.fullscreenElement === stageRef.value) document.exitFullscreen().catch(() => {})
})

const openSettings = () => { moreOpen.value = true }
defineExpose({ stageRef, fullscreen, openSettings })
</script>

<style scoped src="../../assets/lab.css"></style>
