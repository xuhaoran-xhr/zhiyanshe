<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, RouterView, useRoute, useRouter } from 'vue-router'
import {
  ArrowLeft,
  BookOpen,
  Brain,
  ClipboardCheck,
  FileText,
  FileUp,
  History,
  Home,
  KeyRound,
  Maximize2,
  Minus,
  PenLine,
  Puzzle,
  RefreshCcw,
  Route as RouteIcon,
  ShieldCheck,
  Sparkles,
  LogOut,
  X,
} from 'lucide-vue-next'
import { useAppStore } from '@/stores/app'
import { useAuthStore } from '@/stores/auth'
import { usePreviewReturnStore } from '@/stores/previewReturn'
import { useWorkspaceStore } from '@/stores/workspace'
import { modelRequestState, networkState } from '@/api/client'

const app = useAppStore()
const auth = useAuthStore()
const workspace = useWorkspaceStore()
const route = useRoute()
const router = useRouter()
const previewReturn = usePreviewReturnStore()
const loggingOut = ref(false)
const isMaximized = ref(false)

const navSections = [
  {
    label: '总览',
    items: [{ to: '/', label: '首页', icon: Home }],
  },
  {
    label: '工作台',
    items: [
      { to: '/preview', label: '论文预览', icon: FileText },
      { to: '/write', label: '论文写作', icon: PenLine },
      { to: '/ai-reduce', label: '降 AI 检测', icon: Brain },
      { to: '/plagiarism', label: '降查重率', icon: ShieldCheck },
      { to: '/polish', label: '学术润色', icon: Sparkles },
      { to: '/correction', label: '智能纠错', icon: ClipboardCheck },
    ],
  },
  {
    label: '资料',
    items: [
      { to: '/history', label: '历史记录', icon: History },
      { to: '/knowledge', label: '知识库', icon: BookOpen },
      { to: '/skills', label: 'Skills', icon: Puzzle },
      { to: '/backup', label: '备份同步', icon: RefreshCcw },
    ],
  },
  {
    label: '设置',
    items: [
      { to: '/settings/apis', label: 'API 配置', icon: KeyRound },
      { to: '/settings/routing', label: '模型路由', icon: RouteIcon },
      { to: '/settings/prompts', label: '提示词', icon: FileText },
    ],
  },
]

function isSubActive(to: string) {
  if (to === '/') return route.path === '/'
  return route.path === to || route.path.startsWith(`${to}/`)
}

const currentTitle = computed(() => {
  const item = navSections.flatMap((section) => section.items).find((entry) => isSubActive(entry.to))
  return item?.label || '首页'
})

const isAuthRoute = computed(() => route.path.startsWith('/auth/'))
const authPending = computed(() => !auth.checked || auth.loading)
const modelProgressVisible = computed(() => modelRequestState.active > 0)
const modelProgressLabel = computed(() => modelRequestState.message || modelRequestState.phase || modelRequestState.label || '模型任务运行中')
const previewReturnVisible = computed(() => previewReturn.active && !isAuthRoute.value && route.path !== '/preview')

function handleNav(to: string, event: MouseEvent) {
  if (authPending.value) {
    event.preventDefault()
    return
  }
}

async function handleLogout() {
  if (loggingOut.value) return
  loggingOut.value = true
  try {
    await auth.logout()
    window.location.hash = '#/auth/login'
  } finally {
    loggingOut.value = false
  }
}

async function importWorkspacePaper() {
  const doc = await workspace.importCurrentDocument()
  if (doc) {
    previewReturn.clear()
    await router.push('/preview')
  }
}

async function returnToPreview() {
  await router.push('/preview')
}

async function handleWindowControl(action: 'minimize' | 'toggle-maximize' | 'close') {
  const result = await window.paperlabBridge?.windowControl?.(action)
  if (typeof result?.maximized === 'boolean') isMaximized.value = result.maximized
}

onMounted(async () => {
  const dispose = window.paperlabBridge?.onWindowState?.((state) => {
    isMaximized.value = !!state.maximized
  })
  window.addEventListener('beforeunload', () => dispose?.(), { once: true })
  if (!isAuthRoute.value) {
    await app.refreshHealth()
    await app.refreshApis()
  }
})

watch(isAuthRoute, async (value, previous) => {
  if (previous === true && value === false) {
    await app.refreshHealth()
    await app.refreshApis()
  }
})
</script>

<template>
  <!-- Atmospheric watermark — drifts behind everything -->
  <div v-if="networkState.active > 0" class="global-request-indicator" aria-label="请求处理中">
    <span />
  </div>

  <div v-if="modelProgressVisible" class="model-progress-panel" role="status" aria-live="polite">
    <div class="model-progress-head">
      <span>模型处理中</span>
      <strong>{{ modelProgressLabel }}</strong>
    </div>
    <div class="model-progress-track" aria-hidden="true">
      <span :style="{ width: `${Math.max(4, modelRequestState.progress || 0)}%` }" />
    </div>
  </div>

  <button
    v-if="previewReturnVisible"
    class="preview-return-float"
    type="button"
    title="返回论文预览"
    @click="returnToPreview"
  >
    <ArrowLeft :size="15" :stroke-width="2" />
    <span>返回预览</span>
  </button>

  <div class="watermark" aria-hidden="true">
    <div class="watermark-track">PAPERLAB&emsp;ACADEMIC&emsp;ASSISTANT&emsp;PAPERLAB&emsp;ACADEMIC&emsp;ASSISTANT&emsp;PAPERLAB&emsp;ACADEMIC&emsp;ASSISTANT&emsp;</div>
    <div class="watermark-track">纸研社&emsp;学术写作工作台&emsp;纸研社&emsp;学术写作工作台&emsp;纸研社&emsp;学术写作工作台&emsp;纸研社&emsp;学术写作工作台&emsp;</div>
    <div class="watermark-track">WRITE&emsp;POLISH&emsp;REDUCE&emsp;CORRECT&emsp;WRITE&emsp;POLISH&emsp;REDUCE&emsp;CORRECT&emsp;WRITE&emsp;POLISH&emsp;REDUCE&emsp;</div>
    <div class="watermark-track">大语言模型&emsp;本地优先&emsp;大语言模型&emsp;本地优先&emsp;大语言模型&emsp;本地优先&emsp;大语言模型&emsp;本地优先&emsp;</div>
    <div class="watermark-track">LLM&emsp;POWERED&emsp;LLM&emsp;POWERED&emsp;LLM&emsp;POWERED&emsp;LLM&emsp;POWERED&emsp;LLM&emsp;POWERED&emsp;LLM&emsp;POWERED&emsp;</div>
    <div class="watermark-track">论文写作&emsp;降 AI 检测&emsp;降查重率&emsp;学术润色&emsp;智能纠错&emsp;论文写作&emsp;降 AI 检测&emsp;降查重率&emsp;学术润色&emsp;智能纠错&emsp;</div>
    <div class="watermark-track">RESEARCH&emsp;NATURALLY&emsp;RESEARCH&emsp;NATURALLY&emsp;RESEARCH&emsp;NATURALLY&emsp;RESEARCH&emsp;NATURALLY&emsp;</div>
  </div>

  <div class="window-controls-layer" aria-hidden="false">
    <div class="window-drag-region" />
    <div class="window-actions">
      <button type="button" title="最小化" @click="handleWindowControl('minimize')">
        <Minus :size="14" :stroke-width="1.8" />
      </button>
      <button type="button" :title="isMaximized ? '还原' : '最大化'" @click="handleWindowControl('toggle-maximize')">
        <Maximize2 :size="13" :stroke-width="1.8" />
      </button>
      <button class="close" type="button" title="关闭" @click="handleWindowControl('close')">
        <X :size="15" :stroke-width="1.9" />
      </button>
    </div>
  </div>

  <RouterView v-if="isAuthRoute" />

  <div v-else class="app-shell">
    <aside class="app-sidebar">
      <RouterLink to="/" class="brand-lockup" title="纸研社">
        <span class="brand-mark">L</span>
        <span class="brand-text">纸研社</span>
      </RouterLink>

      <nav class="side-nav" aria-label="主导航">
        <section v-for="section in navSections" :key="section.label" class="side-section">
          <div class="side-section-title">{{ section.label }}</div>
          <button
            v-if="section.label === '工作台'"
            class="side-link side-action"
            type="button"
            :disabled="workspace.importing"
            @click="importWorkspacePaper"
          >
            <FileUp :size="17" :stroke-width="1.8" />
            <span>{{ workspace.importing ? '导入中...' : workspace.currentFileName || '导入论文' }}</span>
          </button>
          <RouterLink
            v-for="item in section.items"
            :key="item.to"
            :to="item.to"
            class="side-link"
            :class="{ 'is-active': isSubActive(item.to), 'is-disabled': authPending }"
            :aria-disabled="authPending"
            @click="handleNav(item.to, $event)"
          >
            <component :is="item.icon" :size="17" :stroke-width="1.8" />
            <span>{{ item.label }}</span>
          </RouterLink>
        </section>
      </nav>

      <div class="sidebar-status">
        <div class="account-box">
          <div class="account-name">{{ auth.username || '未登录' }}</div>
          <div class="account-state">{{ auth.offlineText || auth.status?.message || '授权在线' }}</div>
          <button class="logout-button" type="button" :disabled="loggingOut" @click="handleLogout">
            <LogOut :size="14" :stroke-width="1.8" />
            {{ loggingOut ? '退出中...' : '退出登录' }}
          </button>
        </div>
        <div
          class="status-pill"
          :class="{ 'is-ok': app.backendReady, 'is-err': !!app.healthError }"
        >
          <span class="dot" />
          后端 {{ app.health ? app.health.version : app.healthError ? '未连接' : '连接中' }}
        </div>
        <div class="status-caption">
          {{ app.activeApi ? `${app.activeApi.name} · ${app.activeApi.model || '未指定模型'}` : '未选择 API' }}
        </div>
      </div>
    </aside>

    <main class="app-main">
      <header class="page-chrome">
        <div>
          <div class="eyebrow">PaperLab</div>
          <h1>{{ currentTitle }}</h1>
        </div>
      </header>
      <div class="app-page">
        <RouterView />
      </div>
    </main>
  </div>
</template>
