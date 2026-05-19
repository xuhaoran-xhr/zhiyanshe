<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import {
  ArrowRight,
  Brain,
  ClipboardCheck,
  PenLine,
  ShieldCheck,
  Sparkles,
} from 'lucide-vue-next'
import MetricStrip from '@/components/MetricStrip.vue'
import Panel from '@/components/Panel.vue'
import { getJson } from '@/api/modules'
import { useAppStore } from '@/stores/app'
import { useAuthStore } from '@/stores/auth'

const app = useAppStore()
const auth = useAuthStore()
const stats = ref<any>({ total: 0, recent_activity: [], module_ranking: [] })
const usage = ref<any>({ request_count: 0, total_tokens: 0, estimated_cost: 0 })
const loadingDashboard = ref(false)
const authPending = computed(() => !auth.checked || auth.loading)

const modules = [
  { to: '/write', title: '论文写作', desc: '大纲、章节、摘要、参考文献', icon: PenLine },
  { to: '/ai-reduce', title: '降 AI 检测', desc: '去模板化、改表达、看差异', icon: Brain },
  { to: '/plagiarism', title: '降查重率', desc: '相似片段、改写建议、预览', icon: ShieldCheck },
  { to: '/polish', title: '学术润色', desc: '语法、词汇、逻辑、风格', icon: Sparkles },
  { to: '/correction', title: '智能纠错', desc: '格式、引用、数据、合规', icon: ClipboardCheck },
]

async function loadDashboard() {
  if (loadingDashboard.value) return
  loadingDashboard.value = true
  try {
    const [statsResp, usageResp] = await Promise.all([
      getJson('/api/history/stats/dashboard', { period: '30d' }),
      getJson('/api/usage/summary', { range_key: '30d' }).catch(() => usage.value),
    ])
    stats.value = statsResp
    usage.value = usageResp
  } finally {
    loadingDashboard.value = false
  }
}

function blockWhileAuthorizing(event: MouseEvent) {
  if (authPending.value) event.preventDefault()
}

onMounted(loadDashboard)
</script>

<template>
  <div class="stack large">
    <section class="home-brief">
      <div>
        <div class="eyebrow">本地优先 · 学术写作</div>
        <h1>纸研社工作台</h1>
        <p class="muted">导入论文,选择模块,处理后导出。</p>
      </div>
      <div class="toolbar">
        <button class="btn" :disabled="loadingDashboard" @click="loadDashboard">
          {{ loadingDashboard ? '刷新中...' : '刷新' }}
        </button>
        <RouterLink to="/write" class="btn primary" :class="{ 'is-disabled': authPending }" :aria-disabled="authPending" @click="blockWhileAuthorizing">
          {{ authPending ? '授权检查中' : '开始写作' }}
        </RouterLink>
        <RouterLink to="/polish" class="btn" :class="{ 'is-disabled': authPending }" :aria-disabled="authPending" @click="blockWhileAuthorizing">润色文稿</RouterLink>
        <RouterLink to="/settings/apis" class="btn" :class="{ 'is-disabled': authPending }" :aria-disabled="authPending" @click="blockWhileAuthorizing">配置模型</RouterLink>
      </div>
    </section>

    <MetricStrip
      :metrics="[
        { label: '历史', value: stats.total || 0, note: stats.latest_time || '暂无记录' },
        { label: 'API', value: app.apis.length, note: app.activeApi?.name || '未选择' },
        { label: '请求', value: usage.request_count || usage.total_requests || 0, note: '30 日' },
        { label: '后端', value: app.health ? 'OK' : '—', note: app.healthError || '运行中' },
      ]"
    />

    <section class="home-section">
      <div class="section-head compact">
        <h2>常用功能</h2>
      </div>
      <div class="tile-grid">
        <RouterLink
          v-for="item in modules"
          :key="item.to"
          :to="item.to"
          class="tile-card"
          :class="{ 'is-disabled': authPending }"
          :aria-disabled="authPending"
          @click="blockWhileAuthorizing"
        >
          <div class="tc-icon">
            <component :is="item.icon" :size="16" :stroke-width="1.6" />
          </div>
          <div class="tc-title">{{ item.title }}</div>
          <div class="tc-desc">{{ item.desc }}</div>
          <div class="tc-foot">
            进入模块
            <ArrowRight :size="14" :stroke-width="1.8" />
          </div>
        </RouterLink>
      </div>
    </section>

    <Panel title="最近记录" :meta="`${(stats.recent_activity || []).length} 条`">
      <div class="card-list">
        <div
          v-for="item in stats.recent_activity || []"
          :key="`${item.time}-${item.operation}`"
          class="list-item"
        >
          <div class="row">
            <strong>{{ item.operation || '未命名操作' }}</strong>
            <span class="badge">{{ item.module || '未分类' }}</span>
            <div class="spacer" />
            <span class="mono-small">{{ item.time }}</span>
          </div>
        </div>
        <div v-if="!(stats.recent_activity || []).length" class="muted">还没有历史记录。</div>
      </div>
    </Panel>
  </div>
</template>
