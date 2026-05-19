import { defineStore } from 'pinia'
import { fetchHealth, type HealthInfo } from '@/api/health'
import {
  fetchApiList,
  deleteApiConfig as apiDeleteConfig,
  saveApiConfig as apiSaveConfig,
  setActiveApi as apiSetActive,
  testApiConnection,
  type ApiConfigSavePayload,
  type ApiConfigSummary,
  type ConnectionTestResponse,
} from '@/api/config'

interface AppState {
  health: HealthInfo | null
  healthError: string
  loadingHealth: boolean
  apis: ApiConfigSummary[]
  activeApiId: string
  loadingApis: boolean
}

export const useAppStore = defineStore('app', {
  state: (): AppState => ({
    health: null,
    healthError: '',
    loadingHealth: false,
    apis: [],
    activeApiId: '',
    loadingApis: false,
  }),

  getters: {
    activeApi(state): ApiConfigSummary | null {
      return state.apis.find((a) => a.id === state.activeApiId) ?? null
    },
    backendReady(state): boolean {
      return !!state.health?.ok
    },
  },

  actions: {
    async refreshHealth() {
      if (this.loadingHealth) return
      this.loadingHealth = true
      try {
        this.health = await fetchHealth()
        this.healthError = ''
      } catch (err) {
        this.health = null
        this.healthError = (err as Error).message
      } finally {
        this.loadingHealth = false
      }
    },

    async refreshApis() {
      if (this.loadingApis) return
      this.loadingApis = true
      try {
        const resp = await fetchApiList()
        this.apis = resp.apis
        this.activeApiId = resp.active_api
      } finally {
        this.loadingApis = false
      }
    },

    async setActiveApi(apiId: string) {
      if (!apiId || apiId === this.activeApiId) return
      const resp = await apiSetActive(apiId)
      this.apis = resp.apis
      this.activeApiId = resp.active_api
    },

    async testConnection(apiId: string): Promise<ConnectionTestResponse> {
      return await testApiConnection(apiId)
    },

    async saveApi(payload: ApiConfigSavePayload) {
      const resp = await apiSaveConfig(payload)
      this.apis = resp.apis
      this.activeApiId = resp.active_api
    },

    async deleteApi(apiId: string) {
      const resp = await apiDeleteConfig(apiId)
      this.apis = resp.apis
      this.activeApiId = resp.active_api
    },
  },
})
