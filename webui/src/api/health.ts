import { http } from './client'

export interface HealthInfo {
  ok: boolean
  version: string
  data_root: string
}

export async function fetchHealth(): Promise<HealthInfo> {
  const { data } = await http.get<HealthInfo>('/api/health')
  return data
}
