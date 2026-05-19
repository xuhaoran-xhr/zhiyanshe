import { http } from './client'
import { modelRequestState } from './client'
import type { AxiosRequestConfig } from 'axios'

export interface TextResult {
  ok: boolean
  output: string
  data: Record<string, any>
  error: string | null
}

const pendingGets = new Map<string, Promise<any>>()
const JOB_ENDPOINTS = new Set([
  '/api/polish/run',
  '/api/write/outline',
  '/api/write/section',
  '/api/write/table',
  '/api/write/abstract',
  '/api/write/references',
  '/api/write/improve',
  '/api/transform/ai/rewrite',
  '/api/transform/plagiarism/reduce',
  '/api/correction/analyze',
])

function stableStringify(value: unknown): string {
  if (value == null) return ''
  if (typeof value !== 'object') return String(value)
  try {
    return JSON.stringify(value, Object.keys(value as Record<string, unknown>).sort())
  } catch {
    return String(value)
  }
}

function getKey(url: string, params?: Record<string, any>): string {
  return `${url}?${stableStringify(params)}`
}

function sleep(ms: number) {
  return new Promise((resolve) => window.setTimeout(resolve, ms))
}

async function postTextJob<T extends Record<string, any>>(url: string, payload: T): Promise<TextResult> {
  modelRequestState.active += 1
  modelRequestState.label = '模型任务运行中'
  modelRequestState.phase = '提交任务'
  modelRequestState.message = '正在提交到后端'
  modelRequestState.progress = 2
  modelRequestState.startedAt = Date.now()
  try {
    const { data: started } = await http.post<any>('/api/jobs/start', { endpoint: url, payload })
    const jobId = String(started?.job_id || '')
    if (!jobId) throw new Error('后端没有返回任务 ID')
    modelRequestState.jobId = jobId
    modelRequestState.progress = Number(started?.progress || 0)
    modelRequestState.phase = String(started?.phase || '')
    modelRequestState.message = String(started?.message || '')

    for (;;) {
      await sleep(700)
      const jobPollConfig = { __skipModelProgress: true } as AxiosRequestConfig & { __skipModelProgress: boolean }
      const { data: job } = await http.get<any>(`/api/jobs/${jobId}`, jobPollConfig)
      if (modelRequestState.jobId === jobId) {
        modelRequestState.progress = Number(job?.progress || 0)
        modelRequestState.phase = String(job?.phase || '')
        modelRequestState.message = String(job?.message || '')
      }
      if (job?.status === 'succeeded') {
        modelRequestState.progress = 100
        return (job.result || { ok: true, output: '' }) as TextResult
      }
      if (job?.status === 'failed') {
        const result = job.result as TextResult | undefined
        if (result) return result
        throw new Error(String(job?.error || job?.message || '模型任务失败'))
      }
    }
  } finally {
    modelRequestState.active = Math.max(0, modelRequestState.active - 1)
    if (modelRequestState.active === 0) {
      modelRequestState.label = ''
      modelRequestState.phase = ''
      modelRequestState.message = ''
      modelRequestState.progress = 0
      modelRequestState.jobId = ''
    }
  }
}

export const postText = async <T extends Record<string, any>>(url: string, payload: T): Promise<TextResult> => {
  if (JOB_ENDPOINTS.has(url)) return postTextJob(url, payload)
  const { data } = await http.post<TextResult>(url, payload)
  return data
}

export const getJson = async <T = any>(url: string, params?: Record<string, any>): Promise<T> => {
  const key = getKey(url, params)
  const pending = pendingGets.get(key)
  if (pending) return pending
  const request = http.get<T>(url, { params }).then(({ data }) => data)
  pendingGets.set(key, request)
  try {
    return await request
  } finally {
    pendingGets.delete(key)
  }
}

export const postJson = async <T = any>(url: string, payload?: Record<string, any>): Promise<T> => {
  const { data } = await http.post<T>(url, payload || {})
  return data
}

export const patchJson = async <T = any>(url: string, payload?: Record<string, any>): Promise<T> => {
  const { data } = await http.patch<T>(url, payload || {})
  return data
}

export const deleteJson = async <T = any>(url: string): Promise<T> => {
  const { data } = await http.delete<T>(url)
  return data
}
