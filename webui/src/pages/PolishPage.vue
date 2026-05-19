<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import Panel from '@/components/Panel.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import TextWorkbench from '@/components/TextWorkbench.vue'
import { runPolish } from '@/api/polish'
import { postJson } from '@/api/modules'
import { exportLocalDocument, importLocalDocument } from '@/api/files'
import { useWorkbenchTasksStore } from '@/stores/workbenchTasks'
import { useWorkspaceStore } from '@/stores/workspace'

const workspace = useWorkspaceStore()
const workbenchTasks = useWorkbenchTasksStore()
const pageId = 'polish'
const text = ref('本文研究了基于深度学习的中文学术摘要生成方法。在人工智能高速发展的今天，自动文本生成技术已经在多个领域取得了广泛而深入的应用。')
const output = ref('')
const topic = ref('')
const notes = ref('')
const taskType = ref('章节正文')
const polishType = ref('full')
const executionMode = ref('标准模式')
const loading = ref(false)
const error = ref('')
const sourceName = ref('')
let syncingFromStore = false

function extraState() {
  return {
    topic: topic.value,
    notes: notes.value,
    taskType: taskType.value,
    polishType: polishType.value,
    executionMode: executionMode.value,
  }
}

function applyExtra(extra: Record<string, any> = {}) {
  topic.value = String(extra.topic || '')
  notes.value = String(extra.notes || '')
  taskType.value = String(extra.taskType || taskType.value)
  polishType.value = String(extra.polishType || polishType.value)
  executionMode.value = String(extra.executionMode || executionMode.value)
}

function saveDraft() {
  if (syncingFromStore) return
  workbenchTasks.saveDraft(pageId, {
    input: text.value,
    output: output.value,
    mode: polishType.value,
    error: error.value,
    loading: loading.value,
    sourceName: sourceName.value,
    extra: extraState(),
  })
}

function restoreDraft() {
  const saved = workbenchTasks.ensurePage(pageId)
  if (!saved.hasDraft && !saved.taskInputSnapshot) return false
  syncingFromStore = true
  text.value = saved.taskInputSnapshot || saved.input || text.value
  output.value = saved.output || ''
  error.value = saved.error || ''
  loading.value = saved.loading
  sourceName.value = saved.sourceName || sourceName.value
  applyExtra(saved.extra)
  queueMicrotask(() => {
    syncingFromStore = false
  })
  return true
}

function useCurrentDocument() {
  const saved = workbenchTasks.ensurePage(pageId)
  if (saved.hasDraft || saved.taskInputSnapshot) return
  if (!workspace.currentDocument?.text) return
  text.value = workspace.currentDocument.text
  sourceName.value = workspace.currentDocument.fileName
  saveDraft()
}

onMounted(() => {
  if (!restoreDraft()) useCurrentDocument()
})

watch(() => workspace.currentDocument?.loadedAt, useCurrentDocument)
watch([text, output, topic, notes, taskType, polishType, executionMode, error, sourceName], saveDraft)
watch(() => workbenchTasks.pages[pageId]?.updatedAt, () => {
  if (!syncingFromStore) restoreDraft()
})

function clearPage() {
  text.value = ''
  output.value = ''
  error.value = ''
  workbenchTasks.clearPage(pageId)
}

async function submit() {
  loading.value = true
  error.value = ''
  output.value = ''
  workbenchTasks.startTask(pageId, {
    input: text.value,
    output: '',
    mode: polishType.value,
    sourceName: sourceName.value,
    extra: extraState(),
  })
  try {
    const resp = await runPolish({
      text: text.value,
      task_type: taskType.value,
      polish_type: polishType.value,
      execution_mode: executionMode.value,
      topic: topic.value,
      notes: notes.value,
    })
    output.value = resp.output
    if (!resp.ok) error.value = resp.error || '润色失败'
    if (resp.ok) await postJson('/api/history/add', { module: '学术润色', operation: `润色(${polishType.value})`, input_text: text.value, output_text: output.value, extra: { page_state_id: 'polish', topic: topic.value, polish_type: polishType.value, task_type: taskType.value, execution_mode: executionMode.value } })
    workbenchTasks.finishTask(pageId, {
      input: text.value,
      output: output.value,
      mode: polishType.value,
      error: error.value,
      sourceName: sourceName.value,
      extra: extraState(),
    })
  } catch (err) {
    error.value = (err as Error).message
    workbenchTasks.failTask(pageId, error.value)
  } finally {
    loading.value = false
    saveDraft()
  }
}

function copyOutput() {
  if (output.value) window.navigator.clipboard.writeText(output.value)
}

function applyResult() {
  if (!output.value) return
  const saved = workbenchTasks.ensurePage(pageId)
  const selectedText = String(saved.extra?.selectedText || saved.taskInputSnapshot || saved.input || text.value)
  if (saved.extra?.fromPreview && workspace.applyTextReplacement(selectedText, output.value)) {
    text.value = output.value
    output.value = ''
    window.location.hash = '#/preview'
    return
  }
  text.value = output.value
  workspace.updateCurrentText(text.value)
  output.value = ''
}

async function importFile() {
  const doc = await importLocalDocument()
  if (!doc) return
  workspace.setCurrentDocument(doc)
  text.value = doc.text
  sourceName.value = doc.fileName
  output.value = ''
  workbenchTasks.saveDraft(pageId, {
    input: text.value,
    output: '',
    mode: polishType.value,
    error: '',
    loading: false,
    sourceName: sourceName.value,
    taskInputSnapshot: '',
    extra: extraState(),
  })
}

async function exportResult() {
  await exportLocalDocument(output.value || text.value, topic.value || sourceName.value || 'polish_result')
}
</script>

<template>
  <div class="stack large">
    <Panel title="润色设置">
      <div class="stack">
        <div class="form-grid three">
          <div class="field">
            <label>文本类型</label>
            <select v-model="taskType" class="select">
              <option>摘要</option>
              <option>引言</option>
              <option>章节正文</option>
              <option>结论</option>
              <option>大纲</option>
            </select>
          </div>
          <div class="field">
            <label>执行强度</label>
            <select v-model="executionMode" class="select">
              <option>标准模式</option>
              <option>学术强化</option>
              <option>结构重组</option>
              <option>精炼压缩</option>
            </select>
          </div>
          <div class="field">
            <label>题目</label>
            <input v-model="topic" class="input" placeholder="可选" />
          </div>
        </div>
        <SegmentedControl
          v-model="polishType"
          :options="[
            { label: '全面润色', value: 'full' },
            { label: '语法修正', value: 'grammar' },
            { label: '学术词汇', value: 'vocab' },
            { label: '逻辑优化', value: 'logic' },
          ]"
        />
        <div class="field">
          <label>补充说明</label>
          <input v-model="notes" class="input" placeholder="如 保留术语、偏计算机学科表达" />
        </div>
        <div class="toolbar">
          <button class="btn" @click="importFile">导入本地论文</button>
          <button class="btn" :disabled="!output && !text" @click="exportResult">导出文稿</button>
          <span v-if="sourceName" class="badge">{{ sourceName }}</span>
        </div>
      </div>
    </Panel>

    <TextWorkbench
      v-model:input="text"
      :output="output"
      :loading="loading"
      input-title="待润色文本"
      output-title="润色结果"
      @run="submit"
      @clear="clearPage"
      @apply="applyResult"
      @copy="copyOutput"
    >
      <template #run-label>{{ loading ? '润色中...' : '开始润色' }}</template>
    </TextWorkbench>

    <div v-if="error" class="alert error">{{ error }}</div>
  </div>
</template>
