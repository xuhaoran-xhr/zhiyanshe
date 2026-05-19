import { reactive } from 'vue'
import axios, { type AxiosInstance, type InternalAxiosRequestConfig } from 'axios'

/**
 * 后端 base URL 解析:
 *
 * - dev (浏览器/Vite): 走相对路径,Vite proxy 把 /api/* 转给后端 127.0.0.1:7621
 * - 生产 (Electron):    preload 通过 IPC 取真实端口,以 Promise 形式暴露在
 *                       window.paperlabBridge.ready();前端启动时 await 一次,
 *                       拿到形如 "http://127.0.0.1:34812" 的 URL,挂到 axios 实例。
 */

declare global {
  interface Window {
    paperlabBridge?: {
      ready: () => Promise<{
        backendUrl: string
        isElectron: boolean
        version: string
      }>
      openFile?: (options?: Record<string, unknown>) => Promise<string>
      saveFile?: (options?: Record<string, unknown>) => Promise<string>
      windowControl?: (action: 'minimize' | 'toggle-maximize' | 'close') => Promise<{ ok: boolean; maximized?: boolean }>
      onWindowState?: (callback: (state: { maximized?: boolean }) => void) => () => void
    }
  }
}

export const http: AxiosInstance = axios.create({
  baseURL: '',
  timeout: 660_000, // 长论文模型任务需要更长等待
  headers: {
    'Content-Type': 'application/json',
  },
})

export const networkState = reactive({
  active: 0,
  lastStartedAt: 0,
})

export const modelRequestState = reactive({
  active: 0,
  label: '',
  phase: '',
  message: '',
  progress: 0,
  jobId: '',
  startedAt: 0,
})

const pendingMutations = new Set<string>()

type RequestConfigWithMeta = InternalAxiosRequestConfig & {
  __dedupeKey?: string
  __dedupeBlocked?: boolean
  __modelRequest?: boolean
  __skipModelProgress?: boolean
}

function stableStringify(value: unknown): string {
  if (value == null) return ''
  if (typeof value !== 'object') return String(value)
  try {
    return JSON.stringify(value, Object.keys(value as Record<string, unknown>).sort())
  } catch {
    return String(value)
  }
}

function requestKey(config: InternalAxiosRequestConfig): string {
  const method = (config.method || 'get').toLowerCase()
  return [
    method,
    config.baseURL || '',
    config.url || '',
    stableStringify(config.params),
    typeof config.data === 'string' ? config.data : stableStringify(config.data),
  ].join('|')
}

function isMutation(config: InternalAxiosRequestConfig): boolean {
  return !['get', 'head', 'options'].includes((config.method || 'get').toLowerCase())
}

function modelRequestLabel(url = ''): string {
  if (url.startsWith('/api/write/')) return '论文写作任务运行中'
  if (url.startsWith('/api/polish/')) return '学术润色运行中'
  if (url.startsWith('/api/transform/ai/')) return '降 AI 处理运行中'
  if (url.startsWith('/api/transform/plagiarism/')) return '降重处理运行中'
  if (url.startsWith('/api/correction/')) return '智能纠错运行中'
  return ''
}

http.interceptors.request.use((config) => {
  const cfg = config as RequestConfigWithMeta
  if (isMutation(cfg)) {
    const key = requestKey(cfg)
    if (pendingMutations.has(key)) {
      cfg.__dedupeBlocked = true
      return Promise.reject(new Error('请求处理中，请勿重复点击'))
    }
    pendingMutations.add(key)
    cfg.__dedupeKey = key
  }
  networkState.active += 1
  networkState.lastStartedAt = Date.now()
  const label = cfg.__skipModelProgress ? '' : modelRequestLabel(String(cfg.url || ''))
  if (label) {
    cfg.__modelRequest = true
    modelRequestState.active += 1
    modelRequestState.label = label
    modelRequestState.phase = '启动任务'
    modelRequestState.message = '正在提交到后端'
    modelRequestState.progress = 3
    modelRequestState.jobId = ''
    modelRequestState.startedAt = Date.now()
  }
  return cfg
})

http.interceptors.response.use(
  (response) => {
    const cfg = response.config as RequestConfigWithMeta
    if (cfg.__dedupeKey) pendingMutations.delete(cfg.__dedupeKey)
    networkState.active = Math.max(0, networkState.active - 1)
    if (cfg.__modelRequest) {
      modelRequestState.active = Math.max(0, modelRequestState.active - 1)
      if (modelRequestState.active === 0) {
        modelRequestState.label = ''
        modelRequestState.phase = ''
        modelRequestState.message = ''
        modelRequestState.progress = 0
        modelRequestState.jobId = ''
      }
    }
    return response
  },
  (error) => {
    const cfg = error?.config as RequestConfigWithMeta | undefined
    if (cfg?.__dedupeKey) pendingMutations.delete(cfg.__dedupeKey)
    if (cfg && !cfg.__dedupeBlocked) {
      networkState.active = Math.max(0, networkState.active - 1)
    }
    if (cfg?.__modelRequest) {
      modelRequestState.active = Math.max(0, modelRequestState.active - 1)
      if (modelRequestState.active === 0) {
        modelRequestState.label = ''
        modelRequestState.phase = ''
        modelRequestState.message = ''
        modelRequestState.progress = 0
        modelRequestState.jobId = ''
      }
    }
    const detail = error?.response?.data?.detail
    const message = detail || error?.message || '请求失败'
    return Promise.reject(new Error(message))
  },
)

let initPromise: Promise<void> | null = null

/** 在前端入口处 await 一次。dev 模式立即 resolve,Electron 模式等 preload 注入。 */
export function initHttp(): Promise<void> {
  if (initPromise) return initPromise
  initPromise = (async () => {
    if (typeof window !== 'undefined' && window.paperlabBridge?.ready) {
      try {
        const info = await window.paperlabBridge.ready()
        if (info.backendUrl) {
          http.defaults.baseURL = info.backendUrl
        }
      } catch (err) {
        console.error('[http] preload ready failed:', err)
      }
    }
  })()
  return initPromise
}
