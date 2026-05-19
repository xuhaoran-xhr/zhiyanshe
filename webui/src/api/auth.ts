import { http } from './client'

export interface AuthStatus {
  ok: boolean
  authorized: boolean
  online: boolean
  offline: boolean
  username: string
  user: Record<string, unknown>
  device: Record<string, unknown>
  device_id: string
  server_url: string
  last_verified_at: number
  expires_at: number
  offline_remaining_seconds: number
  message: string
}

export interface LoginPayload {
  username: string
  password: string
  remember?: boolean
}

export interface RegisterPayload {
  username: string
  password: string
}

export async function fetchAuthStatus(): Promise<AuthStatus> {
  const { data } = await http.get<AuthStatus>('/api/auth/status')
  return data
}

export async function login(payload: LoginPayload): Promise<AuthStatus> {
  const { data } = await http.post<AuthStatus>('/api/auth/login', payload)
  return data
}

export async function register(payload: RegisterPayload): Promise<AuthStatus> {
  const { data } = await http.post<AuthStatus>('/api/auth/register', payload)
  return data
}

export async function logout(): Promise<AuthStatus> {
  const { data } = await http.post<AuthStatus>('/api/auth/logout')
  return data
}

export async function verifyAuth(): Promise<AuthStatus> {
  const { data } = await http.post<AuthStatus>('/api/auth/verify')
  return data
}
