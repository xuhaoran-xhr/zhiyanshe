<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = defineProps<{
  open: boolean
  before: string
  after: string
  title?: string
  modeLabel?: string
}>()

const emit = defineEmits<{
  close: []
  copy: []
  apply: []
  export: []
}>()

type DiffRow = {
  key: string
  index: number
  before: string
  after: string
  status: 'same' | 'changed' | 'added' | 'removed'
}

const leftPane = ref<HTMLElement | null>(null)
const rightPane = ref<HTMLElement | null>(null)
let syncing = false

const beforeCount = computed(() => props.before.length)
const afterCount = computed(() => props.after.length)
const rows = computed(() => buildDiffRows(props.before, props.after))
const changedCount = computed(() => rows.value.filter((row) => row.status !== 'same').length)

function splitComparableLines(value: string) {
  return String(value || '')
    .split(/\n+/)
    .flatMap((block) => block.split(/(?<=[。！？!?；;])\s*/))
    .map((line) => line.trim())
    .filter(Boolean)
}

function buildDiffRows(beforeText: string, afterText: string): DiffRow[] {
  const beforeLines = splitComparableLines(beforeText)
  const afterLines = splitComparableLines(afterText)
  const result: DiffRow[] = []
  let i = 0
  let j = 0

  while (i < beforeLines.length || j < afterLines.length) {
    const before = beforeLines[i] || ''
    const after = afterLines[j] || ''

    if (before && after && before === after) {
      result.push({ key: `${i}-${j}`, index: result.length + 1, before, after, status: 'same' })
      i += 1
      j += 1
      continue
    }

    if (before && after) {
      const nextAfter = afterLines[j + 1] || ''
      const nextBefore = beforeLines[i + 1] || ''
      if (nextAfter && before === nextAfter) {
        result.push({ key: `add-${i}-${j}`, index: result.length + 1, before: '', after, status: 'added' })
        j += 1
        continue
      }
      if (nextBefore && nextBefore === after) {
        result.push({ key: `remove-${i}-${j}`, index: result.length + 1, before, after: '', status: 'removed' })
        i += 1
        continue
      }
      result.push({ key: `change-${i}-${j}`, index: result.length + 1, before, after, status: 'changed' })
      i += 1
      j += 1
      continue
    }

    if (before) {
      result.push({ key: `remove-${i}`, index: result.length + 1, before, after: '', status: 'removed' })
      i += 1
    } else {
      result.push({ key: `add-${j}`, index: result.length + 1, before: '', after, status: 'added' })
      j += 1
    }
  }

  return result
}

function close() {
  emit('close')
}

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape' && props.open) close()
}

function syncScroll(source: 'left' | 'right') {
  if (syncing) return
  const from = source === 'left' ? leftPane.value : rightPane.value
  const to = source === 'left' ? rightPane.value : leftPane.value
  if (!from || !to) return
  syncing = true
  to.scrollTop = from.scrollTop
  requestAnimationFrame(() => {
    syncing = false
  })
}

watch(
  () => props.open,
  (open) => {
    document.body.style.overflow = open ? 'hidden' : ''
  },
)

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown)
  document.body.style.overflow = ''
})
</script>

<template>
  <Teleport to="body">
    <div v-if="open" class="diff-modal-shell" role="dialog" aria-modal="true">
      <div class="diff-modal-backdrop" />
      <section class="diff-modal">
        <header class="diff-modal-head">
          <div>
            <div class="eyebrow">{{ modeLabel || '去痕对比' }}</div>
            <h2>{{ title || '去痕对比' }}</h2>
          </div>
          <div class="diff-modal-actions">
            <span class="badge">{{ rows.length }} 段</span>
            <span class="badge red">{{ changedCount }} 处变化</span>
            <button class="btn small" :disabled="!after" @click="emit('copy')">复制去痕后</button>
            <button class="btn small" :disabled="!after" @click="emit('export')">导出文稿</button>
            <button class="btn small primary" :disabled="!after" @click="emit('apply')">应用到工作台</button>
            <button class="btn small" @click="close">关闭</button>
          </div>
        </header>

        <div class="diff-modal-body">
          <div class="diff-pane" ref="leftPane" @scroll="syncScroll('left')">
            <div class="diff-pane-title">原文</div>
            <div
              v-for="row in rows"
              :key="`before-${row.key}`"
              class="diff-line"
              :class="`is-${row.status}`"
            >
              <span class="diff-num">{{ String(row.index).padStart(2, '0') }}</span>
              <span class="diff-text">{{ row.before || ' ' }}</span>
            </div>
          </div>

          <div class="diff-pane" ref="rightPane" @scroll="syncScroll('right')">
            <div class="diff-pane-title">去痕后</div>
            <div
              v-for="row in rows"
              :key="`after-${row.key}`"
              class="diff-line"
              :class="`is-${row.status}`"
            >
              <span class="diff-num">{{ String(row.index).padStart(2, '0') }}</span>
              <span class="diff-text">{{ row.after || ' ' }}</span>
            </div>
          </div>
        </div>

        <footer class="diff-modal-foot">
          <span>原文 {{ beforeCount }} 字</span>
          <span>去痕后 {{ afterCount }} 字</span>
          <span>Esc 关闭</span>
        </footer>
      </section>
    </div>
  </Teleport>
</template>
