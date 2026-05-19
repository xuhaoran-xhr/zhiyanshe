<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { Copy, FileDown, PenLine, Wand2 } from 'lucide-vue-next'
import InlineModelProgress from '@/components/InlineModelProgress.vue'
import Panel from '@/components/Panel.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import { postJson, postText } from '@/api/modules'
import { exportLocalDocument, importLocalDocument } from '@/api/files'
import { useWorkbenchTasksStore } from '@/stores/workbenchTasks'
import { useWorkspaceStore } from '@/stores/workspace'

const workspace = useWorkspaceStore()
const workbenchTasks = useWorkbenchTasksStore()
const pageId = 'paper_write'
const task = ref('outline')
const topic = ref('')
const subject = ref('')
const outline = ref('')
const sectionTitle = ref('')
const context = ref('')
const wordCount = ref(1000)
const referenceStyle = ref('GB/T 7714')
const fullText = ref('')
const refsText = ref('')
const output = ref('')
const loading = ref(false)
const error = ref('')
const sourceName = ref('')
let syncingFromStore = false

const taskOptions = [
  { label: '生成大纲', value: 'outline' },
  { label: '章节撰写', value: 'section' },
  { label: '摘要', value: 'abstract' },
  { label: '参考文献', value: 'references' },
  { label: '段落改进', value: 'improve' },
  { label: '表格', value: 'table' },
]

function primaryInput() {
  return topic.value || sectionTitle.value || context.value || fullText.value || refsText.value || outline.value
}

function extraState() {
  return {
    task: task.value,
    topic: topic.value,
    subject: subject.value,
    outline: outline.value,
    sectionTitle: sectionTitle.value,
    context: context.value,
    wordCount: wordCount.value,
    referenceStyle: referenceStyle.value,
    fullText: fullText.value,
    refsText: refsText.value,
  }
}

function applyExtra(extra: Record<string, any> = {}) {
  task.value = String(extra.task || task.value)
  topic.value = String(extra.topic || '')
  subject.value = String(extra.subject || '')
  outline.value = String(extra.outline || '')
  sectionTitle.value = String(extra.sectionTitle || '')
  context.value = String(extra.context || '')
  wordCount.value = Number(extra.wordCount || wordCount.value || 1000)
  referenceStyle.value = String(extra.referenceStyle || referenceStyle.value)
  fullText.value = String(extra.fullText || '')
  refsText.value = String(extra.refsText || '')
}

function saveDraft() {
  if (syncingFromStore) return
  workbenchTasks.saveDraft(pageId, {
    input: primaryInput(),
    output: output.value,
    mode: task.value,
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
  fullText.value = workspace.currentDocument.text
  context.value = workspace.currentDocument.text.slice(0, 4000)
  sourceName.value = workspace.currentDocument.fileName
  saveDraft()
}

onMounted(() => {
  if (!restoreDraft()) useCurrentDocument()
})

watch(() => workspace.currentDocument?.loadedAt, useCurrentDocument)
watch([task, topic, subject, outline, sectionTitle, context, wordCount, referenceStyle, fullText, refsText, output, error, sourceName], saveDraft)
watch(() => workbenchTasks.pages[pageId]?.updatedAt, () => {
  if (!syncingFromStore) restoreDraft()
})

async function run() {
  loading.value = true
  error.value = ''
  output.value = ''
  workbenchTasks.startTask(pageId, {
    input: primaryInput(),
    output: '',
    mode: task.value,
    sourceName: sourceName.value,
    extra: extraState(),
  })
  try {
    let resp
    if (task.value === 'outline') {
      resp = await postText('/api/write/outline', { topic: topic.value, subject: subject.value, reference_style: referenceStyle.value })
    } else if (task.value === 'section') {
      resp = await postText('/api/write/section', { outline: outline.value, section_title: sectionTitle.value, context: context.value, word_count: wordCount.value, reference_style: referenceStyle.value })
    } else if (task.value === 'abstract') {
      resp = await postText('/api/write/abstract', { full_text: fullText.value, language: '中文' })
    } else if (task.value === 'references') {
      resp = await postText('/api/write/references', { refs_text: refsText.value, style: referenceStyle.value })
    } else if (task.value === 'table') {
      resp = await postText('/api/write/table', { outline: outline.value, section_title: sectionTitle.value, context: context.value, word_count: wordCount.value, reference_style: referenceStyle.value })
    } else {
      resp = await postText('/api/write/improve', { paragraph: context.value, direction: '学术化' })
    }
    output.value = resp.output
    if (!resp.ok) error.value = resp.error || '处理失败'
    if (resp.ok) {
      await postJson('/api/history/add', { module: '论文写作', operation: taskOptions.find((x) => x.value === task.value)?.label || task.value, input_text: topic.value || sectionTitle.value || context.value || fullText.value || refsText.value, output_text: output.value, extra: { page_state_id: 'paper_write', paper_title: topic.value } })
    }
    workbenchTasks.finishTask(pageId, {
      input: primaryInput(),
      output: output.value,
      mode: task.value,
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

function copy() {
  if (output.value) navigator.clipboard.writeText(output.value)
}

async function importFile() {
  const doc = await importLocalDocument()
  if (!doc) return
  workspace.setCurrentDocument(doc)
  fullText.value = doc.text
  context.value = doc.text.slice(0, 4000)
  sourceName.value = doc.fileName
  output.value = ''
  workbenchTasks.saveDraft(pageId, {
    input: primaryInput(),
    output: '',
    mode: task.value,
    error: '',
    loading: false,
    sourceName: sourceName.value,
    taskInputSnapshot: '',
    extra: extraState(),
  })
}

async function exportResult() {
  await exportLocalDocument(output.value || fullText.value || context.value, topic.value || sourceName.value || 'paper_write_result')
}
</script>

<template>
  <div class="page-grid two">
    <Panel title="写作参数">
      <div class="stack">
        <SegmentedControl v-model="task" :options="taskOptions" />
        <div class="form-grid">
          <div class="field">
            <label>论文题目</label>
            <input v-model="topic" class="input" placeholder="输入论文题目" />
          </div>
          <div class="field">
            <label>学科领域</label>
            <input v-model="subject" class="input" placeholder="如 管理学 / 计算机 / 教育学" />
          </div>
        </div>
        <div class="form-grid">
          <div class="field">
            <label>引用格式</label>
            <select v-model="referenceStyle" class="select">
              <option>GB/T 7714</option>
              <option>APA</option>
              <option>MLA</option>
            </select>
          </div>
          <div class="field">
            <label>目标字数</label>
            <input v-model.number="wordCount" class="input" type="number" min="200" step="100" />
          </div>
        </div>
        <div class="field">
          <label>论文大纲</label>
          <textarea v-model="outline" class="textarea" placeholder="章节撰写或表格生成时使用" />
        </div>
        <div class="field">
          <label>章节标题 / 段落 / 上下文</label>
          <input v-model="sectionTitle" class="input" placeholder="章节标题" />
          <textarea v-model="context" class="textarea" placeholder="核心观点、补充材料或待改进段落" />
        </div>
        <div class="field">
          <label>全文 / 参考文献</label>
          <textarea v-model="fullText" class="textarea" placeholder="摘要生成使用全文" />
          <textarea v-model="refsText" class="textarea" placeholder="参考文献格式化使用" />
        </div>
        <div class="toolbar">
          <button class="btn" @click="importFile">导入本地论文</button>
          <button class="btn primary" :disabled="loading" @click="run"><Wand2 :size="15" />{{ loading ? '生成中...' : '执行写作任务' }}</button>
          <button class="btn" :disabled="!output && !fullText && !context" @click="exportResult">导出文稿</button>
          <span v-if="sourceName" class="badge">{{ sourceName }}</span>
        </div>
        <InlineModelProgress v-if="loading" label="正在生成论文内容，请稍候" />
        <div v-if="error" class="alert error">{{ error }}</div>
      </div>
    </Panel>

    <Panel title="生成结果">
      <template #actions>
        <button class="btn small" :disabled="!output" @click="copy"><Copy :size="14" />复制</button>
        <button class="btn small" :disabled="!output"><FileDown :size="14" />导出</button>
      </template>
      <div class="result-box">
        <span v-if="!output" class="muted"><PenLine :size="16" /> 生成结果会显示在这里。</span>
        <template v-else>{{ output }}</template>
      </div>
    </Panel>
  </div>
</template>
