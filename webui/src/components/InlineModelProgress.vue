<script setup lang="ts">
import { computed } from 'vue'
import { modelRequestState } from '@/api/client'

defineProps<{
  label?: string
}>()

const progress = computed(() => Math.max(0, Math.min(100, Number(modelRequestState.progress || 0))))
const progressText = computed(() => `${Math.round(progress.value)}%`)
const statusText = computed(() => modelRequestState.message || modelRequestState.phase || '正在处理文本，请稍候')
</script>

<template>
  <div class="inline-model-progress" role="status" aria-live="polite">
    <div class="inline-model-progress-meta">
      <span>模型进度</span>
      <strong>{{ statusText || label }}</strong>
      <em>{{ progressText }}</em>
    </div>
    <div class="inline-model-progress-track" aria-hidden="true">
      <span :style="{ width: `${progress}%` }" />
    </div>
  </div>
</template>
