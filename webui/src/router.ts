import { createRouter, createWebHashHistory, type RouteRecordRaw } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const routes: RouteRecordRaw[] = [
  {
    path: '/auth/login',
    name: 'login',
    component: () => import('@/pages/LoginPage.vue'),
    meta: { public: true, title: '登录', subtitle: '账号授权' },
  },
  {
    path: '/auth/register',
    name: 'register',
    component: () => import('@/pages/LoginPage.vue'),
    meta: { public: true, title: '注册', subtitle: '账号授权' },
  },
  {
    path: '/',
    name: 'home',
    component: () => import('@/pages/HomePage.vue'),
    meta: { title: '纸研社', subtitle: '本地优先的学术写作控制台' },
  },
  {
    path: '/preview',
    name: 'preview',
    component: () => import('@/pages/DocumentPreviewPage.vue'),
    meta: { title: '论文预览', subtitle: '查看全文并选段进入工作台' },
  },
  {
    path: '/write',
    name: 'write',
    component: () => import('@/pages/WritePage.vue'),
    meta: { title: '论文写作', subtitle: '大纲、章节、摘要与参考文献生成' },
  },
  {
    path: '/ai-reduce',
    name: 'aiReduce',
    component: () => import('@/pages/AIReducePage.vue'),
    meta: { title: '降 AI 检测', subtitle: '表达自检、去模板化与报告标注处理' },
  },
  {
    path: '/plagiarism',
    name: 'plagiarism',
    component: () => import('@/pages/PlagiarismPage.vue'),
    meta: { title: '降查重率', subtitle: '重复风险诊断、相似片段与改写' },
  },
  {
    path: '/polish',
    name: 'polish',
    component: () => import('@/pages/PolishPage.vue'),
    meta: { title: '学术润色', subtitle: '语法、词汇、逻辑与综合润色' },
  },
  {
    path: '/correction',
    name: 'correction',
    component: () => import('@/pages/CorrectionPage.vue'),
    meta: { title: '智能纠错', subtitle: '格式、引用、数据表达与合规检查' },
  },
  {
    path: '/history',
    name: 'history',
    component: () => import('@/pages/HistoryPage.vue'),
    meta: { title: '历史记录', subtitle: '版本、差异、回滚与导出' },
  },
  {
    path: '/knowledge',
    name: 'knowledge',
    component: () => import('@/pages/KnowledgePage.vue'),
    meta: { title: '知识库', subtitle: '项目资料、场景绑定与上下文预算' },
  },
  {
    path: '/skills',
    name: 'skills',
    component: () => import('@/pages/SkillsPage.vue'),
    meta: { title: 'Skills', subtitle: '技能安装、启用、绑定与动作测试' },
  },
  {
    path: '/backup',
    name: 'backup',
    component: () => import('@/pages/BackupPage.vue'),
    meta: { title: '备份同步', subtitle: '本地数据、WebDAV 设置与同步策略' },
  },
  {
    path: '/settings/apis',
    name: 'settingsApis',
    component: () => import('@/pages/SettingsPage.vue'),
    meta: { title: 'API 配置', subtitle: '服务商、模型、密钥与连接测试' },
  },
  {
    path: '/settings/routing',
    name: 'routing',
    component: () => import('@/pages/RoutingPage.vue'),
    meta: { title: '模型路由', subtitle: '按功能与场景分配模型' },
  },
  {
    path: '/settings/prompts',
    name: 'prompts',
    component: () => import('@/pages/PromptsPage.vue'),
    meta: { title: '提示词管理', subtitle: '场景模板、激活版本与变量校验' },
  },
]

export const router = createRouter({
  history: createWebHashHistory(),
  routes,
})

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  const isAuthRoute = to.meta.public === true
  if (!auth.checked) {
    await auth.refresh()
  } else if (auth.loading) {
    await auth.refresh()
  }
  if (!isAuthRoute && !auth.authorized) {
    return { path: '/auth/login', query: { next: to.fullPath } }
  }
  if (isAuthRoute && auth.authorized) {
    return { path: '/' }
  }
  return true
})
