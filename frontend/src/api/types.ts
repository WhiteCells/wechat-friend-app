export interface Admin {
  id: number
  username: string
  created_at: string
  last_login_at: string | null
}

export interface TokenResponse {
  access_token: string
  token_type: 'bearer'
  expires_in: number
  admin: Admin
}

export type CodeStatus = 'available' | 'bound' | 'disabled'
export type CodeExpiryMode = 'permanent' | 'days' | 'date'

export interface DeviceBrief {
  id: number
  machine_id: string
  machine_name: string
  os_info: string | null
  is_online: boolean
  last_seen_at: string
}

export interface BoundCodeBrief {
  id: number
  code: string
  note: string | null
  bound_at: string
}

export interface RevokedDevice {
  id: number
  machine_id: string
  machine_name: string
  reason: string | null
  revoked_at: string
}

export interface RevokedCode {
  id: number
  code_id: number
  code: string
  reason: string | null
  revoked_at: string
}

export interface ActivationCode {
  id: number
  code: string
  status: CodeStatus
  note: string | null
  bound_at: string | null
  expires_at: string | null
  is_expired: boolean
  created_at: string
  bound_device: DeviceBrief | null
  revoked_devices: RevokedDevice[]
}

export interface Device {
  id: number
  machine_id: string
  machine_name: string
  os_info: string | null
  first_seen_at: string
  last_seen_at: string
  is_online: boolean
  bound_code: BoundCodeBrief | null
  revoked_codes: RevokedCode[]
}

export interface ActivationEvent {
  id: number
  code_value: string
  machine_id: string | null
  machine_name: string | null
  action: 'bound' | 'unbound' | 'disabled' | 'enabled' | 'rebind_allowed'
  actor: string
  detail: string | null
  created_at: string
}

export interface DashboardStats {
  total_codes: number
  available_codes: number
  bound_codes: number
  disabled_codes: number
  total_devices: number
  online_devices: number
  offline_devices: number
  occupancy_rate: number
}

export interface DashboardResponse {
  stats: DashboardStats
  recent_events: ActivationEvent[]
  generated_at: string
}

export interface CreatedCodesResponse {
  items: ActivationCode[]
  count: number
}

export interface UnbindResponse {
  message: string
  code: ActivationCode
}

export interface CreateCodePayload {
  count: number
  note?: string | null
  custom_code?: string | null
  expiry_mode: CodeExpiryMode
  valid_days?: number | null
  expires_at?: string | null
}
