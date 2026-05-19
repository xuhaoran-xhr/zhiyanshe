<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Brain, ClipboardCheck, FileUp, ShieldCheck, Sparkles } from 'lucide-vue-next'
import type { DocumentBlock, DocumentParagraphBlock, DocumentTableBlock } from '@/api/files'
import { usePreviewReturnStore } from '@/stores/previewReturn'
import { useWorkbenchTasksStore } from '@/stores/workbenchTasks'
import { useWorkspaceStore } from '@/stores/workspace'

const router = useRouter()
const workspace = useWorkspaceStore()
const workbenchTasks = useWorkbenchTasksStore()
const previewReturn = usePreviewReturnStore()
const previewBody = ref<HTMLElement | null>(null)

const menu = reactive({
  visible: false,
  x: 0,
  y: 0,
  text: '',
})

const actions = [
  { label: '降 AI 检测', path: '/ai-reduce', pageId: 'ai_reduce', icon: Brain, mode: 'light' },
  { label: '降查重率', path: '/plagiarism', pageId: 'plagiarism', icon: ShieldCheck, mode: 'light' },
  { label: '学术润色', path: '/polish', pageId: 'polish', icon: Sparkles, mode: 'full' },
  { label: '智能纠错', path: '/correction', pageId: 'correction', icon: ClipboardCheck, mode: 'auto' },
]

const documentBlocks = computed<DocumentBlock[]>(() => {
  const blocks = workspace.currentDocument?.blocks || []
  if (blocks.length) return blocks
  return splitTextBlocks(workspace.currentDocument?.text || '')
})

const wordCount = computed(() => workspace.currentDocument?.text?.length || 0)
const paragraphCount = computed(() => documentBlocks.value.filter((block) => block.type === 'paragraph').length)
const tableCount = computed(() => documentBlocks.value.filter((block) => block.type === 'table').length)
const highlightText = computed(() => workspace.currentDocument?.highlightText || '')
const highlightedBlockIndex = computed(() => {
  const mark = highlightText.value.trim()
  if (!mark) return -1
  return documentBlocks.value.findIndex((block) => {
    if (block.type === 'paragraph') return block.text.includes(mark)
    return block.rows.some((row) => row.some((cell) => String(cell || '').includes(mark)))
  })
})

function splitTextBlocks(text: string): DocumentParagraphBlock[] {
  return String(text || '')
    .split(/\n{2,}/)
    .map((part) => part.trim())
    .filter(Boolean)
    .map((text) => ({ type: 'paragraph', text }))
}

function paragraphClass(block: DocumentParagraphBlock) {
  const level = headingLevel(block)
  return {
    'is-heading-1': level === 1,
    'is-heading-2': level === 2,
    'is-heading-3': level === 3,
    'is-center': normalizeAlignment(block.alignment) === 'center',
    'is-right': normalizeAlignment(block.alignment) === 'right',
    'is-toc': !!block.is_toc_like,
  }
}

function headingLevel(block: DocumentParagraphBlock) {
  const outline = Number(block.outline_level ?? -1)
  if (outline >= 0 && outline <= 2) return outline + 1
  const style = `${block.style_name || ''} ${block.style_id || ''}`.toLowerCase()
  if (style.includes('heading 1') || style.includes('标题 1') || style.includes('title')) return 1
  if (style.includes('heading 2') || style.includes('标题 2')) return 2
  if (style.includes('heading 3') || style.includes('标题 3')) return 3
  const size = Number(block.font_size_pt || 0)
  const bold = Number(block.bold_ratio || 0)
  if (size >= 18 || (size >= 16 && bold > 0.65)) return 1
  if (size >= 15 || (size >= 14 && bold > 0.65)) return 2
  return 0
}

function normalizeAlignment(value?: string) {
  const alignment = String(value || '').toLowerCase()
  if (alignment.includes('center') || alignment === '1') return 'center'
  if (alignment.includes('right') || alignment === '2') return 'right'
  return 'left'
}

function cellAlign(block: DocumentTableBlock, row: number, col: number) {
  return normalizeAlignment(block.cell_alignments?.[row]?.[col])
}

function hideMenu() {
  menu.visible = false
}

function rememberScroll() {
  if (workspace.currentDocument) previewReturn.setScrollY(window.scrollY)
}

function selectedTextInsidePreview() {
  const selection = window.getSelection()
  if (!selection || selection.rangeCount === 0) return ''
  const text = selection.toString().trim()
  if (!text || !previewBody.value) return ''
  const range = selection.getRangeAt(0)
  const start = range.startContainer.nodeType === Node.ELEMENT_NODE
    ? range.startContainer as Element
    : range.startContainer.parentElement
  const end = range.endContainer.nodeType === Node.ELEMENT_NODE
    ? range.endContainer as Element
    : range.endContainer.parentElement
  if (!start || !end) return ''
  if (!previewBody.value.contains(start) || !previewBody.value.contains(end)) return ''
  return text.replace(/\s+\n/g, '\n').replace(/[ \t]{2,}/g, ' ')
}

async function handleContextMenu(event: MouseEvent) {
  const text = selectedTextInsidePreview()
  if (!text) {
    hideMenu()
    return
  }
  event.preventDefault()
  menu.text = text
  menu.visible = true
  await nextTick()
  const width = 192
  const height = 188
  menu.x = Math.min(event.clientX, window.innerWidth - width - 12)
  menu.y = Math.min(event.clientY, window.innerHeight - height - 12)
}

function openWorkbench(action: typeof actions[number]) {
  const selectedText = menu.text.trim()
  if (!selectedText) return
  workbenchTasks.saveDraft(action.pageId, {
    input: selectedText,
    output: '',
    mode: action.mode,
    analysis: null,
    error: '',
    loading: false,
    jobId: '',
    sourceName: workspace.currentDocument?.fileName || '',
    taskInputSnapshot: '',
    extra: {
      fromPreview: true,
      selectedText,
      sourcePath: workspace.currentDocument?.path || '',
    },
  })
  previewReturn.activate({
    targetPath: action.path,
    sourceName: workspace.currentDocument?.fileName || '',
    selectedText,
    scrollY: window.scrollY,
  })
  hideMenu()
  router.push(action.path)
}

async function importAndPreview() {
  const doc = await workspace.importCurrentDocument()
  if (doc) previewReturn.clear()
}

function handleKeyDown(event: KeyboardEvent) {
  if (event.key === 'Escape') hideMenu()
}

window.addEventListener('click', hideMenu)
window.addEventListener('keydown', handleKeyDown)
window.addEventListener('scroll', rememberScroll, { passive: true })

onMounted(() => {
  if (previewReturn.scrollY > 0) {
    requestAnimationFrame(() => {
      window.scrollTo({ top: previewReturn.scrollY, behavior: 'auto' })
    })
  }
})

onBeforeUnmount(() => {
  rememberScroll()
  window.removeEventListener('click', hideMenu)
  window.removeEventListener('keydown', handleKeyDown)
  window.removeEventListener('scroll', rememberScroll)
})
</script>

<template>
  <div class="preview-page">
    <section v-if="!workspace.currentDocument" class="preview-empty">
      <div class="preview-empty-mark">L</div>
      <h2>导入论文</h2>
      <button class="btn primary" :disabled="workspace.importing" @click="importAndPreview">
        <FileUp :size="16" :stroke-width="1.9" />
        {{ workspace.importing ? '导入中...' : '选择文件' }}
      </button>
      <div v-if="workspace.error" class="alert error">{{ workspace.error }}</div>
    </section>

    <template v-else>
      <header class="preview-toolbar">
        <div class="preview-file">
          <strong>{{ workspace.currentDocument.fileName }}</strong>
          <span>{{ workspace.currentDocument.sourceType || 'document' }} · {{ wordCount }} 字 · {{ paragraphCount }} 段 · {{ tableCount }} 表</span>
        </div>
        <button class="btn" :disabled="workspace.importing" @click="importAndPreview">
          <FileUp :size="16" :stroke-width="1.9" />
          {{ workspace.importing ? '导入中...' : '重新导入' }}
        </button>
      </header>

      <article ref="previewBody" class="document-preview" @contextmenu="handleContextMenu">
        <template v-for="(block, index) in documentBlocks" :key="index">
          <p
            v-if="block.type === 'paragraph'"
            class="preview-paragraph"
            :class="[paragraphClass(block), { 'is-highlighted': index === highlightedBlockIndex }]"
          >
            {{ block.text }}
          </p>

          <figure
            v-else
            class="preview-table-wrap"
            :class="{ 'is-three-line': block.table_style === 'three_line', 'is-highlighted': index === highlightedBlockIndex }"
          >
            <figcaption v-if="block.caption">{{ block.caption }}</figcaption>
            <table class="preview-table">
              <tbody>
                <tr v-for="(row, rowIndex) in block.rows" :key="rowIndex">
                  <td
                    v-for="(cell, colIndex) in row"
                    :key="colIndex"
                    :class="{
                      'is-header': rowIndex === 0 && block.has_header !== false,
                      'is-center': cellAlign(block, rowIndex, colIndex) === 'center',
                      'is-right': cellAlign(block, rowIndex, colIndex) === 'right',
                    }"
                  >
                    {{ cell }}
                  </td>
                </tr>
              </tbody>
            </table>
          </figure>
        </template>
      </article>

      <div
        v-if="menu.visible"
        class="preview-context-menu"
        :style="{ left: `${menu.x}px`, top: `${menu.y}px` }"
        @click.stop
      >
        <button
          v-for="action in actions"
          :key="action.path"
          type="button"
          @click="openWorkbench(action)"
        >
          <component :is="action.icon" :size="15" :stroke-width="1.9" />
          <span>{{ action.label }}</span>
        </button>
      </div>
    </template>
  </div>
</template>

<style scoped>
.preview-page {
  min-height: calc(100vh - 148px);
  display: grid;
  grid-template-rows: auto minmax(0, 1fr);
  gap: 16px;
}

.preview-empty {
  min-height: calc(100vh - 220px);
  display: grid;
  place-items: center;
  align-content: center;
  gap: 18px;
  border: 1px solid var(--color-border);
  background: rgba(255, 255, 255, 0.92);
}

.preview-empty-mark {
  width: 46px;
  height: 46px;
  display: grid;
  place-items: center;
  background: var(--color-ink);
  color: #ffffff;
  font-size: 24px;
  font-weight: 900;
}

.preview-empty h2 {
  font-size: 32px;
  line-height: 1;
}

.preview-toolbar {
  min-height: 54px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 0 0 14px;
  border-bottom: 1px solid var(--color-border);
}

.preview-file {
  min-width: 0;
  display: grid;
  gap: 4px;
}

.preview-file strong {
  min-width: 0;
  color: var(--color-ink);
  font-size: 18px;
  font-weight: 850;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.preview-file span {
  color: var(--color-muted);
  font-family: var(--font-mono);
  font-size: 12px;
}

.document-preview {
  width: min(1180px, 100%);
  min-height: calc(100vh - 236px);
  margin: 0 auto;
  padding: 42px clamp(28px, 5vw, 72px) 72px;
  border: 1px solid var(--color-border);
  background: rgba(255, 255, 255, 0.96);
  color: var(--color-body);
  user-select: text;
}

.preview-paragraph {
  margin: 0 0 14px;
  color: var(--color-body);
  font-size: 16px;
  line-height: 1.92;
  text-align: justify;
  word-break: break-word;
}

.preview-paragraph.is-heading-1 {
  margin: 28px 0 18px;
  color: var(--color-ink);
  font-size: 30px;
  font-weight: 900;
  line-height: 1.25;
  text-align: left;
}

.preview-paragraph.is-heading-2 {
  margin: 24px 0 14px;
  color: var(--color-ink);
  font-size: 23px;
  font-weight: 850;
  line-height: 1.35;
  text-align: left;
}

.preview-paragraph.is-heading-3 {
  margin: 18px 0 10px;
  color: var(--color-ink);
  font-size: 19px;
  font-weight: 800;
  line-height: 1.45;
  text-align: left;
}

.preview-paragraph.is-center {
  text-align: center;
}

.preview-paragraph.is-right {
  text-align: right;
}

.preview-paragraph.is-toc {
  color: #777777;
}

.preview-paragraph.is-highlighted {
  outline: 2px solid var(--color-ink);
  outline-offset: 6px;
  background: #f3f3f3;
}

.preview-table-wrap {
  margin: 22px 0 26px;
  overflow-x: auto;
}

.preview-table-wrap.is-highlighted {
  outline: 2px solid var(--color-ink);
  outline-offset: 6px;
  background: #f3f3f3;
}

.preview-table-wrap figcaption {
  margin-bottom: 8px;
  color: var(--color-ink);
  font-size: 14px;
  font-weight: 800;
}

.preview-table {
  min-width: 620px;
  border: 1px solid var(--color-border-strong);
  background: #ffffff;
}

.preview-table td {
  border: 1px solid var(--color-border);
  padding: 10px 12px;
  color: var(--color-body);
  font-size: 14px;
  line-height: 1.65;
  white-space: pre-wrap;
}

.preview-table td.is-header {
  color: var(--color-ink);
  font-weight: 800;
}

.preview-table td.is-center {
  text-align: center;
}

.preview-table td.is-right {
  text-align: right;
}

.preview-table-wrap.is-three-line .preview-table {
  border-left: 0;
  border-right: 0;
}

.preview-table-wrap.is-three-line .preview-table td {
  border-left: 0;
  border-right: 0;
}

.preview-context-menu {
  position: fixed;
  z-index: 3500;
  width: 180px;
  display: grid;
  padding: 6px;
  border: 1px solid var(--color-ink);
  background: rgba(255, 255, 255, 0.98);
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
}

.preview-context-menu button {
  height: 38px;
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 0 10px;
  border: 0;
  background: transparent;
  color: var(--color-ink);
  font-size: 13px;
  font-weight: 750;
  text-align: left;
}

.preview-context-menu button:hover {
  background: var(--color-ink);
  color: #ffffff;
}

@media (max-width: 820px) {
  .preview-toolbar {
    align-items: flex-start;
    flex-direction: column;
  }

  .document-preview {
    padding: 28px 18px 56px;
  }
}
</style>
