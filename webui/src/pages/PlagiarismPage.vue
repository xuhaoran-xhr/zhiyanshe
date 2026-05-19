<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import Panel from '@/components/Panel.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import TextWorkbench from '@/components/TextWorkbench.vue'
import { postJson, postText } from '@/api/modules'
import { exportLocalDocument, importLocalDocument } from '@/api/files'
import { useWorkbenchTasksStore } from '@/stores/workbenchTasks'
import { useWorkspaceStore } from '@/stores/workspace'

const workspace = useWorkspaceStore()
const workbenchTasks = useWorkbenchTasksStore()
const pageId = 'plagiarism'
const text = ref('本文围绕数字化转型对企业创新绩效的影响展开研究，数字化转型能够提升企业资源配置效率。')
const sourceText = ref('')
const output = ref('')
const mode = ref('light')
const analysis = ref<any>(null)
const loading = ref(false)
const error = ref('')
const sourceName = ref('')
let syncingFromStore = false

function saveDraft() {
  if (syncingFromStore) return
  workbenchTasks.saveDraft(pageId, {
    input: text.value,
    output: output.value,
    mode: mode.value,
    analysis: analysis.value,
    error: error.value,
    loading: loading.value,
    sourceName: sourceName.value,
    extra: { sourceText: sourceText.value },
  })
}

function restoreDraft() {
  const saved = workbenchTasks.ensurePage(pageId)
  if (!saved.hasDraft && !saved.taskInputSnapshot) return false
  syncingFromStore = true
  text.value = saved.taskInputSnapshot || saved.input || text.value
  output.value = saved.output || ''
  mode.value = saved.mode || mode.value
  analysis.value = saved.analysis
  error.value = saved.error || ''
  loading.value = saved.loading
  sourceName.value = saved.sourceName || sourceName.value
  sourceText.value = String(saved.extra?.sourceText || '')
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
watch([text, sourceText, output, mode, analysis, error, sourceName], saveDraft)
watch(() => workbenchTasks.pages[pageId]?.updatedAt, () => {
  if (!syncingFromStore) restoreDraft()
})

function clearPage() {
  text.value = ''
  output.value = ''
  analysis.value = null
  error.value = ''
  workbenchTasks.clearPage(pageId)
}

async function analyze() {
  error.value = ''
  const resp = await postText('/api/transform/plagiarism/analyze', { text: text.value, source_text: sourceText.value })
  analysis.value = resp.data
  if (!resp.ok) error.value = resp.error || '分析失败'
  saveDraft()
}

async function run() {
  loading.value = true
  error.value = ''
  output.value = ''
  workbenchTasks.startTask(pageId, {
    input: text.value,
    output: '',
    mode: mode.value,
    analysis: analysis.value,
    sourceName: sourceName.value,
    extra: { sourceText: sourceText.value },
  })
  try {
    const resp = await postText('/api/transform/plagiarism/reduce', { text: text.value, source_text: sourceText.value, mode: mode.value })
    output.value = resp.output
    if (!resp.ok) error.value = resp.error || '降重失败'
    if (resp.ok) await postJson('/api/history/add', { module: '降查重率', operation: `降重(${mode.value})`, input_text: text.value, output_text: output.value, extra: { page_state_id: 'plagiarism' } })
    workbenchTasks.finishTask(pageId, {
      input: text.value,
      output: output.value,
      mode: mode.value,
      analysis: analysis.value,
      error: error.value,
      sourceName: sourceName.value,
      extra: { sourceText: sourceText.value },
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
  analysis.value = null
  workbenchTasks.saveDraft(pageId, {
    input: text.value,
    output: '',
    mode: mode.value,
    analysis: null,
    error: '',
    loading: false,
    sourceName: sourceName.value,
    taskInputSnapshot: '',
    extra: { sourceText: sourceText.value },
  })
}

async function exportResult() {
  await exportLocalDocument(output.value || text.value, sourceName.value || 'plagiarism_result')
}
</script>

<template>
  <div class="stack large">
    <Panel title="降重设置">
      <div class="stack">
        <SegmentedControl
          v-model="mode"
          :options="[
            { label: '轻度降重', value: 'light' },
            { label: '中度降重', value: 'medium' },
            { label: '深度降重', value: 'deep' },
          ]"
        />
        <div class="field">
          <label>相似来源文本</label>
          <textarea v-model="sourceText" class="textarea" placeholder="可粘贴查重报告中的相似来源片段，用于更精准地降低重复。" />
        </div>
        <div class="toolbar">
          <button class="btn" @click="analyze">重复风险诊断</button>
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
      input-title="原文 / 标红片段"
      output-title="降重结果"
      @run="run"
      @clear="clearPage"
      @apply="applyResult"
      @copy="copyOutput"
    >
      <template #run-label>{{ loading ? '处理中...' : '执行降重' }}</template>
    </TextWorkbench>

    <div v-if="error" class="alert error">{{ error }}</div>

    <Panel v-if="analysis" title="风险摘要">
      <div class="page-grid two">
        <div class="result-box">{{ JSON.stringify(analysis.repeat_risk, null, 2) }}</div>
        <div class="result-box">{{ JSON.stringify(analysis.citation, null, 2) }}</div>
      </div>
    </Panel>
  </div>
</template>
