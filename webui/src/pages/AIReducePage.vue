<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import DiffModal from '@/components/DiffModal.vue'
import Panel from '@/components/Panel.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import TextWorkbench from '@/components/TextWorkbench.vue'
import { postJson, postText } from '@/api/modules'
import { exportLocalDocument, importLocalDocument } from '@/api/files'
import { useWorkbenchTasksStore } from '@/stores/workbenchTasks'
import { useWorkspaceStore } from '@/stores/workspace'

const workspace = useWorkspaceStore()
const workbenchTasks = useWorkbenchTasksStore()
const pageId = 'ai_reduce'
const text = ref('随着人工智能技术的快速发展，相关研究在多个领域取得了显著进展，具有重要的理论意义和实践价值。')
const output = ref('')
const mode = ref('light')
const analysis = ref<any>(null)
const loading = ref(false)
const error = ref('')
const sourceName = ref('')
const showDiffModal = ref(false)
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
watch([text, output, mode, analysis, error, sourceName], saveDraft)
watch(() => workbenchTasks.pages[pageId]?.updatedAt, () => {
  if (!syncingFromStore) restoreDraft()
})

const aiFeatures = computed(() => analysis.value?.ai_features || {})
const logicFlow = computed(() => analysis.value?.logic_flow || {})

const riskLabel = computed(() => aiFeatures.value.risk_level || '未评估')
const riskScore = computed(() => Number(aiFeatures.value.score || 0))
const featureList = computed(() => aiFeatures.value.features || [])
const flaggedSentences = computed(() => aiFeatures.value.sentences_flagged || [])
const issueList = computed(() => logicFlow.value.issues || [])
const focusSegments = computed(() => logicFlow.value.focus_segments || [])
const modeLabel = computed(() => {
  if (mode.value === 'deep') return '深度重构'
  if (mode.value === 'academic') return '学术拟合'
  return '轻度去痕'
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
  const resp = await postText('/api/transform/ai/analyze', { text: text.value })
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
  })
  try {
    const resp = await postText('/api/transform/ai/rewrite', { text: text.value, mode: mode.value })
    output.value = resp.output
    if (!resp.ok) error.value = resp.error || '改写失败'
    if (resp.ok) await postJson('/api/history/add', { module: '降AI检测', operation: `去痕改写(${mode.value})`, input_text: text.value, output_text: output.value, extra: { page_state_id: 'ai_reduce' } })
    workbenchTasks.finishTask(pageId, {
      input: text.value,
      output: output.value,
      mode: mode.value,
      analysis: analysis.value,
      error: error.value,
      sourceName: sourceName.value,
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
  })
}

async function exportResult() {
  await exportLocalDocument(output.value || text.value, sourceName.value || 'ai_reduce_result')
}
</script>

<template>
  <div class="stack large">
    <Panel title="处理模式">
      <div class="toolbar">
        <SegmentedControl
          v-model="mode"
          :options="[
            { label: '轻度去痕', value: 'light' },
            { label: '深度重构', value: 'deep' },
            { label: '学术拟合', value: 'academic' },
          ]"
        />
        <button class="btn" @click="analyze">本地自检</button>
        <button class="btn" @click="importFile">导入本地论文</button>
        <button class="btn" :disabled="!output && !text" @click="exportResult">导出文稿</button>
        <span v-if="sourceName" class="badge">{{ sourceName }}</span>
      </div>
    </Panel>

    <TextWorkbench
      v-model:input="text"
      :output="output"
      :loading="loading"
      input-title="原文 / 检测报告正文"
      output-title="去痕结果"
      @run="run"
      @clear="clearPage"
      @apply="applyResult"
      @copy="copyOutput"
    >
      <template #run-label>{{ loading ? '处理中...' : '执行去痕' }}</template>
      <template #output-actions>
        <button class="btn small" :disabled="!output" @click="showDiffModal = true">
          查看对比
        </button>
      </template>
    </TextWorkbench>

    <div v-if="error" class="alert error">{{ error }}</div>

    <DiffModal
      :open="showDiffModal"
      :before="text"
      :after="output"
      title="去痕对比"
      :mode-label="modeLabel"
      @close="showDiffModal = false"
      @copy="copyOutput"
      @export="exportResult"
      @apply="applyResult(); showDiffModal = false"
    />

    <Panel v-if="analysis" title="自检摘要">
      <div class="page-grid two">
        <div class="summary-box">
          <div class="summary-head">
            <div>
              <div class="summary-label">AI 痕迹风险</div>
              <div class="summary-value">{{ riskLabel }}</div>
            </div>
            <span class="summary-score">{{ riskScore }}</span>
          </div>
          <div class="summary-grid">
            <div><span>命中特征</span><strong>{{ featureList.length }}</strong></div>
            <div><span>标记句子</span><strong>{{ flaggedSentences.length }}</strong></div>
          </div>
          <div class="summary-list">
            <div v-if="!featureList.length" class="muted">未发现明显模板化特征。</div>
            <div v-for="item in featureList" :key="item" class="summary-item">{{ item }}</div>
          </div>
        </div>

        <div class="summary-box">
          <div class="summary-head">
            <div>
              <div class="summary-label">逻辑流畅度</div>
              <div class="summary-value">{{ logicFlow.flow_score ?? '—' }}</div>
            </div>
            <span class="summary-score">{{ logicFlow.paragraph_count || 0 }}</span>
          </div>
          <div class="summary-grid">
            <div><span>句子数</span><strong>{{ logicFlow.sentence_count || 0 }}</strong></div>
            <div><span>过渡命中</span><strong>{{ logicFlow.transition_hits || 0 }}</strong></div>
            <div><span>过渡率</span><strong>{{ logicFlow.transition_rate || 0 }}</strong></div>
            <div><span>长句</span><strong>{{ logicFlow.long_sentence_count || 0 }}</strong></div>
          </div>
          <div class="summary-list">
            <div v-if="!issueList.length && !focusSegments.length" class="muted">逻辑衔接未发现明显问题。</div>
            <div v-for="item in issueList" :key="`issue-${item}`" class="summary-item">{{ item }}</div>
            <div v-for="item in focusSegments" :key="`focus-${item}`" class="summary-item">{{ item }}</div>
          </div>
        </div>
      </div>
    </Panel>
  </div>
</template>
