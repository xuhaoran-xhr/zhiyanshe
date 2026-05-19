<script setup lang="ts">
import InlineModelProgress from './InlineModelProgress.vue'
import Panel from './Panel.vue'

defineProps<{
  input: string
  output: string
  inputTitle?: string
  outputTitle?: string
  loading?: boolean
}>()

const emit = defineEmits<{
  'update:input': [value: string]
  run: []
  clear: []
  apply: []
  copy: []
}>()
</script>

<template>
  <div class="page-grid two">
    <Panel :title="inputTitle || '原文输入'">
      <template #actions>
        <slot name="input-actions" />
      </template>
      <div class="stack">
        <textarea
          class="textarea tall"
          :value="input"
          placeholder="粘贴或导入论文文本..."
          @input="emit('update:input', ($event.target as HTMLTextAreaElement).value)"
        />
        <div class="toolbar">
          <span class="badge">{{ input.length }} 字</span>
          <button class="btn primary" :disabled="loading || !input.trim()" @click="emit('run')">
            <slot name="run-label">{{ loading ? '处理中...' : '运行' }}</slot>
          </button>
          <button class="btn" :disabled="loading" @click="emit('clear')">清空</button>
        </div>
        <InlineModelProgress v-if="loading" />
      </div>
    </Panel>

    <Panel :title="outputTitle || '结果预览'">
      <template #actions>
        <slot name="output-actions" />
        <button class="btn small" :disabled="!output" @click="emit('copy')">复制</button>
        <button class="btn small primary" :disabled="!output" @click="emit('apply')">应用到工作台</button>
      </template>
      <div class="result-box">
        <span v-if="!output" class="muted">结果会显示在这里。</span>
        <template v-else>{{ output }}</template>
      </div>
    </Panel>
  </div>
</template>
