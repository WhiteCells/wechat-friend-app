import type {
  ActivationCode,
  Admin,
  CreatedCodesResponse,
  CreateCodePayload,
  DashboardResponse,
  Device,
  TokenResponse,
  UnbindResponse,
} from './types'

export const TOKEN_STORAGE_KEY = 'activation-console.token'
export const UNAUTHORIZED_EVENT = 'activation-console:unauthorized'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? '/api/v1'

interface ApiOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'
  body?: unknown
  auth?: boolean
  signal?: AbortSignal
}

export class ApiError extends Error {
  readonly status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

export function getStoredToken(): string | null {
  return window.localStorage.getItem(TOKEN_STORAGE_KEY)
}

export function storeToken(token: string): void {
  window.localStorage.setItem(TOKEN_STORAGE_KEY, token)
}

export function clearStoredToken(): void {
  window.localStorage.removeItem(TOKEN_STORAGE_KEY)
}

function normalizeErrorDetail(detail: unknown): string {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        if (typeof item === 'object' && item !== null && 'msg' in item) {
          return String(item.msg)
        }
        return String(item)
      })
      .join('；')
  }
  return '请求失败，请稍后重试'
}

export async function apiRequest<T>(
  path: string,
  { method = 'GET', body, auth = true, signal }: ApiOptions = {},
): Promise<T> {
  const headers = new Headers()
  const token = auth ? getStoredToken() : null
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (body !== undefined) headers.set('Content-Type', 'application/json')

  let response: Response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method,
      headers,
      signal,
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    throw new ApiError('无法连接服务器，请确认后端服务已启动', 0)
  }

  if (response.status === 401 && auth) {
    window.dispatchEvent(new CustomEvent(UNAUTHORIZED_EVENT))
  }

  const contentType = response.headers.get('content-type') ?? ''
  const payload =
    response.status === 204
      ? null
      : contentType.includes('application/json')
        ? await response.json()
        : await response.text()

  if (!response.ok) {
    const detail =
      typeof payload === 'object' && payload !== null && 'detail' in payload
        ? normalizeErrorDetail(payload.detail)
        : normalizeErrorDetail(payload)
    throw new ApiError(detail, response.status)
  }

  return payload as T
}

export const api = {
  login: (username: string, password: string) =>
    apiRequest<TokenResponse>('/admin/auth/login', {
      method: 'POST',
      body: { username, password },
      auth: false,
    }),
  me: () => apiRequest<Admin>('/admin/auth/me'),
  dashboard: () => apiRequest<DashboardResponse>('/admin/dashboard'),
  codes: () => apiRequest<ActivationCode[]>('/admin/activation-codes'),
  devices: () => apiRequest<Device[]>('/admin/devices'),
  allowDeviceRebind: (deviceId: number) =>
    apiRequest<Device>(`/admin/devices/${deviceId}/allow-rebind`, {
      method: 'POST',
    }),
  createCodes: (payload: CreateCodePayload) =>
    apiRequest<CreatedCodesResponse>('/admin/activation-codes', {
      method: 'POST',
      body: payload,
    }),
  setCodeStatus: (codeId: number, status: 'available' | 'disabled') =>
    apiRequest<ActivationCode>(`/admin/activation-codes/${codeId}/status`, {
      method: 'POST',
      body: { status },
    }),
  unbindCode: (codeId: number, reason?: string) =>
    apiRequest<UnbindResponse>(`/admin/activation-codes/${codeId}/unbind`, {
      method: 'POST',
      body: { reason: reason || null },
    }),
}
