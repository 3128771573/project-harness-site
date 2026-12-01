<template>
  <article class="marx-question">
    <div class="marx-question-meta">
      <div class="marx-question-kind">
        <span class="marx-question-id">题库 #{{ question.id }} · {{ TYPES[question.type] }}题</span>
        <span v-if="dailyKind" class="marx-daily-kind">{{ dailyKind }}</span>
      </div>
      <span>在 {{ question.homework.length }} 次作业中出现过</span>
    </div>
    <h2 tabindex="-1">{{ question.stem }}</h2>
    <p v-if="!revealed && question.type === 'multiple'" class="marx-choice-count">
      <span>{{ practice ? '可选多项，选完提交' : '可选多项' }}</span><span aria-live="polite">已选 {{ choices.length }} 项</span>
    </p>
    <div class="marx-options" :class="`marx-options--${question.type}`" role="group" :aria-label="`${TYPES[question.type]}选项`">
      <button v-for="key in Object.keys(question.options)" :key="key" type="button"
        :aria-pressed="revealed ? undefined : choices.includes(key)"
        :disabled="revealed" :class="optionClass(key)" @click="$emit('choose', key)">
        <span v-if="question.type !== 'judge' || judgeResultIcon(key)" class="marx-choice-icon" aria-hidden="true">
          <AppIcon v-if="question.type === 'judge'" :name="judgeResultIcon(key)" />
          <AppIcon v-else-if="question.type === 'multiple'" name="check" />
        </span>
        <span class="marx-choice-text"><b v-if="question.type !== 'judge'">{{ key }}</b>{{ optionText(question, key) }}</span>
        <small v-if="revealed && optionStatus(key)">{{ optionStatus(key) }}</small>
      </button>
    </div>
    <div v-if="revealed" class="marx-answer" :class="{ 'marx-incorrect': result === false }">
      <div role="status">
        <div class="marx-answer-heading">
          <span v-if="result !== null" class="marx-answer-mark"><AppIcon :name="result ? 'check' : 'close'" /></span>
          <strong v-if="result !== null">{{ result ? '答对了' : '答错了' }}</strong>
          <strong class="marx-answer-key">参考答案：{{ answerLabel(question) }}</strong>
        </div>
        <p>{{ explanation }}</p>
        <p v-if="annotate && question.note">{{ question.note }}</p>
      </div>
      <slot name="feedback-actions" />
    </div>
  </article>
</template>

<script setup>
import { computed } from 'vue'
import AppIcon from './AppIcon.vue'
import { TYPES, answerLabel, optionText } from '../utils/marxPractice'

const props = defineProps({
  question: { type: Object, required: true }, choices: { type: Array, default: () => [] },
  revealed: Boolean, practice: Boolean, result: { default: null },
  annotate: { type: Boolean, default: true },
  dailyKind: { type: String, default: '' },
})
defineEmits(['choose'])

const explanation = computed(() => {
  if (!props.question.explanation) return '本题暂无解析。'
  return props.annotate ? props.question.explanation : '完成这组题后可查看对照解析。'
})

function optionClass(key) {
  return {
    'marx-selected': props.choices.includes(key),
    'marx-correct': props.revealed && props.question.answer.includes(key),
    'marx-mistaken': props.revealed && props.choices.includes(key) && !props.question.answer.includes(key),
  }
}

function optionStatus(key) {
  if (props.question.type !== 'multiple' || props.result !== false) return ''
  const correct = props.question.answer.includes(key)
  const selected = props.choices.includes(key)
  if (correct && !selected) return '漏选'
  if (!correct && selected) return '误选'
  return ''
}

function judgeResultIcon(key) {
  if (!props.revealed) return ''
  if (props.question.answer.includes(key)) return 'check'
  return props.choices.includes(key) ? 'close' : ''
}
</script>
