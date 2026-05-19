import { http } from './client'

export interface ApiConfigSummary {
  id: string
  name: string
  handler: string
  provider: string
  base_url: string
  model: string
  has_credentials: boolean
  is_active: boolean
}

export interface ApiListResponse {
  apis: ApiConfigSummary[]
  active_api: string
}

export interface ConnectionTestResponse {
  ok: boolean
  message: string
  detail: string | null
}

export interface ApiPreset {
  id: string
  label: string
  website: string
  docs_url: string
  base_url: string
  model: string
  api_format: string
  auth_field: string
  auth_value_mode: string
  handler_name: string
  model_list_strategy: string
  static_models: string[]
  credential_hint: string
}

export interface ApiProtocol {
  id: string
  label: string
  handler_name: string
  model_list_strategy: string
  auth_options: Array<Record<string, string>>
  credential_hint: string
}

export interface ApiPresetResponse {
  presets: ApiPreset[]
  protocols: ApiProtocol[]
}

export interface ApiConfigSavePayload {
  api_id?: string
  name: string
  handler: string
  service_provider?: string
  provider_type?: string
  base_url?: string
  api_key?: string
  key?: string
  model?: string
  api_format?: string
  auth_field?: string
  auth_value_mode?: string
  website?: string
  extra?: Record<string, unknown>
}

export interface ApiModelListResponse {
  ok: boolean
  models: string[]
  message: string
}

export interface ApiSyncStatus {
  enabled: boolean
  last_synced_at: number
  pending_push: boolean
  remote_version: number
  last_error: string
  has_sync_secret: boolean
  needs_password: boolean
  logged_in: boolean
}

export async function fetchApiList(): Promise<ApiListResponse> {
  const { data } = await http.get<ApiListResponse>('/api/config/apis')
  return data
}

export async function setActiveApi(apiId: string): Promise<ApiListResponse> {
  const { data } = await http.post<ApiListResponse>('/api/config/active', {
    api_id: apiId,
  })
  return data
}

export async function testApiConnection(apiId: string): Promise<ConnectionTestResponse> {
  const { data } = await http.post<ConnectionTestResponse>('/api/config/test', {
    api_id: apiId,
  })
  return data
}

export async function fetchApiPresets(): Promise<ApiPresetResponse> {
  const { data } = await http.get<ApiPresetResponse>('/api/config/presets')
  return data
}

export async function saveApiConfig(payload: ApiConfigSavePayload): Promise<ApiListResponse> {
  const { data } = await http.post<ApiListResponse>('/api/config/apis', payload)
  return data
}

export async function fetchApiModels(payload: ApiConfigSavePayload): Promise<ApiModelListResponse> {
  const { data } = await http.post<ApiModelListResponse>('/api/config/models', payload)
  return data
}

export async function deleteApiConfig(apiId: string): Promise<ApiListResponse> {
  const { data } = await http.delete<ApiListResponse>(`/api/config/apis/${apiId}`)
  return data
}

export async function fetchApiSyncStatus(): Promise<ApiSyncStatus> {
  const { data } = await http.get<ApiSyncStatus>('/api/config/sync/status')
  return data
}

export async function pushApiSync(password = ''): Promise<ApiSyncStatus> {
  const { data } = await http.post<ApiSyncStatus>('/api/config/sync/push', { password })
  return data
}

export async function pullApiSync(password = ''): Promise<ApiSyncStatus> {
  const { data } = await http.post<ApiSyncStatus>('/api/config/sync/pull', { password })
  return data
}

export async function enableApiSync(password = ''): Promise<ApiSyncStatus> {
  const { data } = await http.post<ApiSyncStatus>('/api/config/sync/enable', { password })
  return data
}

export async function disableApiSync(): Promise<ApiSyncStatus> {
  const { data } = await http.post<ApiSyncStatus>('/api/config/sync/disable')
  return data
}
