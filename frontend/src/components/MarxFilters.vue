<template>
  <div class="marx-filter-grid">
    <label>章节<select aria-label="章节" :value="modelValue.chapter" @change="update('chapter', $event.target.value)">
      <option value="">全库</option><option v-for="(name, index) in chapters" :key="name" :value="String(index)">{{ name }}</option>
    </select></label>
    <label>作业<select aria-label="作业" :value="modelValue.homework" @change="update('homework', $event.target.value)">
      <option value="">全部作业</option><option v-for="n in 12" :key="n" :value="String(n)">第 {{ n }} 次</option>
    </select></label>
    <label v-if="withType">题型<select aria-label="题型" :value="modelValue.type" @change="update('type', $event.target.value)">
      <option value="">所有题型</option><option v-for="(name, key) in TYPES" :key="key" :value="key">{{ name }}</option>
    </select></label>
  </div>
</template>

<script setup>
import { TYPES } from '../utils/marxPractice'
const props = defineProps({ modelValue: { type: Object, required: true }, chapters: { type: Array, required: true }, withType: Boolean })
const emit = defineEmits(['update:modelValue'])
function update(key, value) { emit('update:modelValue', { ...props.modelValue, [key]: value }) }
</script>
