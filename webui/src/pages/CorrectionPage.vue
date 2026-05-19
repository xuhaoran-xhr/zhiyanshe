<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import InlineModelProgress from '@/components/InlineModelProgress.vue'
import Panel from '@/components/Panel.vue'
import { postJson, postText } from '@/api/modules'
import { exportLocalDocument, importLocalDocument } from '@/api/files'
import { useWorkbenchTasksStore } from '@/stores/workbenchTasks'
import { useWorkspaceStore } from '@/stores/workspace'

const workspace = useWorkspaceStore()
const workbenchTasks = useWorkbenchTasksStore()
const pageId = 'correction'
const text = ref('本文  研究了AI写作。随着人工智能的发展，具有重要的理论意义和实践价值。已有研究表明该方法有效。')
const run = ref<any>(null)
const corrected = ref('')
const citationStyle = ref('auto')
const loading = ref(false)
const error = ref('')
const sourceName = ref('')
let syncingFromStore = false

const issues = computed(() => run.value?.issues || [])

function saveDraft() {
  if (syncingFromStore) return
  workbenchTasks.saveDraft(pageId, {
    input: text.value,
    output: corrected.value,
    mode: citationStyle.value,
    analysis: run.value,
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
  corrected.value = saved.output || ''
  citationStyle.value = saved.mode || citationStyle.value
  run.value = saved.analysis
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
watch([text, corrected, citationStyle, run, error, sourceName], saveDraft)
watch(() => workbenchTasks.pages[pageId]?.updatedAt, () => {
  if (!syncingFromStore) restoreDraft()
})

async function analyze() {
  loading.value = true
  error.value = ''
  run.value = null
  workbenchTasks.startTask(pageId, {
    input: text.value,
    output: '',
    mode: citationStyle.value,
    analysis: null,
    sourceName: sourceName.value,
  })
  try {
    const resp = await postText('/api/correction/analyze', { text: text.value, citation_style: citationStyle.value, source_kind: 'manual' })
    run.value = resp.data
    corrected.value = resp.data?.corrected_text || text.value
    if (!resp.ok) error.value = resp.error || '纠错失败'
    workbenchTasks.finishTask(pageId, {
      input: text.value,
      output: corrected.value,
      mode: citationStyle.value,
      analysis: run.value,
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

async function applyAuto() {
  const ids = issues.value.filter((x: any) => x.auto_fixable).map((x: any) => x.id)
  const resp = await postText('/api/correction/apply', { text: text.value, issues: issues.value, ids })
  corrected.value = resp.data.corrected_text
  const saved = workbenchTasks.ensurePage(pageId)
  const selectedText = String(saved.extra?.selectedText || saved.taskInputSnapshot || saved.input || text.value)
  if (saved.extra?.fromPreview && workspace.applyTextReplacement(selectedText, corrected.value)) {
    text.value = corrected.value
    window.location.hash = '#/preview'
  } else {
    workspace.updateCurrentText(corrected.value)
  }
  await postJson('/api/history/add', { module: '智能纠错', operation: '自动修复', input_text: text.value, output_text: corrected.value, extra: { page_state_id: 'correction' } })
}

async function importFile() {
  const doc = await importLocalDocument()
  if (!doc) return
  workspace.setCurrentDocument(doc)
  text.value = doc.text
  sourceName.value = doc.fileName
  corrected.value = ''
  run.value = null
  workbenchTasks.saveDraft(pageId, {
    input: text.value,
    output: '',
    mode: citationStyle.value,
    analysis: null,
    error: '',
    loading: false,
    sourceName: sourceName.value,
    taskInputSnapshot: '',
  })
}

async function exportResult() {
  await exportLocalDocument(corrected.value || text.value, sourceName.value || 'correction_result')
}
</script>

<template>
  <div class="stack large">
    <div class="page-grid two">
      <Panel title="文稿输入">
        <div class="stack">
          <div class="field">
            <label>引用规范</label>
            <select v-model="citationStyle" class="select">
              <option value="auto">自动识别</option>
              <option>GB/T 7714</option>
              <option>APA</option>
              <option>MLA</option>
            </select>
          </div>
          <textarea v-model="text" class="textarea tall" />
          <div class="toolbar">
            <button class="btn primary" :disabled="loading || !text.trim()" @click="analyze">{{ loading ? '检查中...' : '执行智能纠错' }}</button>
            <button class="btn" @click="importFile">导入本地论文</button>
            <button class="btn" :disabled="!corrected && !text" @click="exportResult">导出文稿</button>
            <span v-if="sourceName" class="badge">{{ sourceName }}</span>
          </div>
          <InlineModelProgress v-if="loading" label="正在检查文稿问题，请稍候" />
        </div>
      </Panel>

      <Panel title="修正预览">
        <template #actions>
          <button class="btn small" :disabled="!issues.length" @click="applyAuto">应用自动修复</button>
        </template>
        <div class="result-box">{{ corrected || '修正文稿会显示在这里。' }}</div>
      </Panel>
    </div>

    <div v-if="error" class="alert error">{{ error }}</div>

    <Panel title="问题列表" :meta="`${issues.length} 项`">
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>级别</th>
              <th>分类</th>
              <th>问题</th>
              <th>建议</th>
              <th>自动</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="issue in issues" :key="issue.id">
              <td><span class="badge red">{{ issue.severity }}</span></td>
              <td>{{ issue.category }}</td>
              <td><strong>{{ issue.title }}</strong><div class="muted">{{ issue.message }}</div></td>
              <td>{{ issue.suggestion || issue.replacement || '需人工核验' }}</td>
              <td>{{ issue.auto_fixable ? '是' : '否' }}</td>
            </tr>
            <tr v-if="!issues.length">
              <td colspan="5" class="muted">尚未执行检查。</td>
            </tr>
          </tbody>
        </table>
      </div>
    </Panel>

    <Panel v-if="run?.report_text" title="纠错报告">
      <div class="result-box">{{ run.report_text }}</div>
    </Panel>
  </div>
</template>
