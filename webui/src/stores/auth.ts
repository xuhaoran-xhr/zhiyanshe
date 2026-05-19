import { defineStore } from 'pinia'
import {
  fetchAuthStatus,
  login as apiLogin,
  logout as apiLogout,
  register as apiRegister,
  verifyAuth,
  type AuthStatus,
} from '@/api/auth'

interface AuthState {
  status: AuthStatus | null
  loading: boolean
  checked: boolean
  error: string
}

let refreshPromise: Promise<AuthStatus | null> | null = null
let verifyPromise: Promise<AuthStatus | null> | null = null

export const useAuthStore = defineStore('auth', {
  state: (): AuthState => ({
    status: null,
    loading: false,
    checked: false,
    error: '',
  }),

  getters: {
    authorized(state): boolean {
      return !!state.status?.authorized
    },
    ready(state): boolean {
      return state.checked && !state.loading
    },
    username(state): string {
      return state.status?.username || ''
    },
    offlineText(state): string {
      const seconds = state.status?.offline_remaining_seconds || 0
      if (!state.status?.offline || seconds <= 0) return ''
      const hours = Math.floor(seconds / 3600)
      if (hours >= 24) return `离线剩余 ${Math.floor(hours / 24)} 天`
      return `离线剩余 ${Math.max(1, hours)} 小时`
    },
  },

  actions: {
    async refresh() {
      if (refreshPromise) return refreshPromise
      this.loading = true
      refreshPromise = (async () => {
        try {
          this.status = await fetchAuthStatus()
          this.error = ''
          return this.status
        } catch (err) {
          this.error = (err as Error).message
          if (!this.status?.authorized) this.status = null
          return this.status
        } finally {
          this.checked = true
          this.loading = false
          refreshPromise = null
        }
      })()
      return refreshPromise
    },

    async verify() {
      if (verifyPromise) return verifyPromise
      this.loading = true
      verifyPromise = (async () => {
        try {
          this.status = await verifyAuth()
          this.error = ''
          return this.status
        } catch (err) {
          this.error = (err as Error).message
          if (!this.status?.authorized) this.status = null
          throw err
        } finally {
          this.checked = true
          this.loading = false
          verifyPromise = null
        }
      })()
      return verifyPromise
    },

    async login(username: string, password: string, remember = true) {
      if (this.loading) throw new Error('请求处理中，请勿重复点击')
      this.loading = true
      try {
        this.status = await apiLogin({ username, password, remember })
        this.error = ''
      } catch (err) {
        this.error = (err as Error).message
        throw err
      } finally {
        this.checked = true
        this.loading = false
      }
    },

    async register(username: string, password: string) {
      if (this.loading) throw new Error('请求处理中，请勿重复点击')
      this.loading = true
      try {
        this.status = await apiRegister({ username, password })
        this.error = ''
      } catch (err) {
        this.error = (err as Error).message
        throw err
      } finally {
        this.checked = true
        this.loading = false
      }
    },

    async logout() {
      if (this.loading) return this.status as AuthStatus
      this.loading = true
      try {
        this.status = await apiLogout()
        this.error = ''
      } finally {
        this.checked = true
        this.loading = false
      }
    },
  },
})
