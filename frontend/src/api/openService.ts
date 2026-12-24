import http from '@/api/http'

export interface OpenClientOut {
  id: number
  client_code: string
  client_name: string
  description?: string | null
  contact?: string | null
  owner_name?: string | null
  status: 'ACTIVE' | 'DISABLED' | string
  api_key_prefix: string
  rate_limit_qpm: number
  concurrency_limit: number
  violation_threshold: number
  degrade_seconds: number
  degraded_until?: string | null
  degrade_reason?: string | null
  is_builtin: boolean
  last_used_at?: string | null
  authorized_dataset_count: number
  created_at?: string | null
  updated_at?: string | null
}

export interface OpenClientDatasetOut {
  dataset_id: number
  dataset_code: string
  dataset_name: string
  status?: string | null
}

export interface OpenClientDetail extends OpenClientOut {
  api_key?: string | null
  authorized_datasets: OpenClientDatasetOut[]
}

export interface OpenClientPayload {
  client_name?: string
  client_code?: string | null
  description?: string | null
  contact?: string | null
  owner_name?: string | null
  status?: string
  rate_limit_qpm?: number
  concurrency_limit?: number
  violation_threshold?: number
  degrade_seconds?: number
  dataset_ids?: number[]
}

export interface OpenCallLog {
  id: number
  request_id: string
  client_id?: number | null
  client_code?: string | null
  client_name?: string | null
  method: string
  path: string
  endpoint?: string | null
  dataset_code?: string | null
  indicator_code?: string | null
  status_code: number
  success: boolean
  error_code?: string | null
  error_message?: string | null
  duration_ms: number
  request_payload?: string | null
  response_rows?: number | null
  client_ip?: string | null
  user_agent?: string | null
  created_at?: string | null
}

export interface OpenLogPage {
  items: OpenCallLog[]
  total: number
  page: number
  page_size: number
}

export interface OpenMonitorSummary {
  today_calls: number
  today_success: number
  today_errors: number
  success_rate: number
  avg_duration_ms: number
  active_clients: number
  degraded_clients: number
  rate_limited: number
  concurrency_limited: number
  auto_degraded: number
}

export interface OpenClientStat {
  client_id: number
  client_code: string
  client_name: string
  status: string
  today_calls: number
  today_errors: number
  avg_duration_ms: number
  last_used_at?: string | null
  degraded_until?: string | null
  is_degraded: boolean
}

export interface OpenTimelinePoint {
  hour: string
  calls: number
  errors: number
  avg_duration_ms: number
}

export function listOpenClients(params?: Record<string, unknown>) {
  return http.get<OpenClientOut[]>('/open-clients', { params }).then((r) => r.data)
}

export function createOpenClient(payload: OpenClientPayload) {
  return http.post<OpenClientDetail>('/open-clients', payload).then((r) => r.data)
}

export function getOpenClient(clientId: number) {
  return http.get<OpenClientDetail>('/open-clients/' + clientId).then((r) => r.data)
}

export function updateOpenClient(clientId: number, payload: OpenClientPayload) {
  return http.patch<OpenClientDetail>('/open-clients/' + clientId, payload).then((r) => r.data)
}

export function rotateOpenClientKey(clientId: number) {
  return http.post<OpenClientDetail>('/open-clients/' + clientId + '/rotate-key').then((r) => r.data)
}

export function setOpenClientDatasets(clientId: number, datasetIds: number[]) {
  return http
    .put<OpenClientDetail>('/open-clients/' + clientId + '/datasets', { dataset_ids: datasetIds })
    .then((r) => r.data)
}

export function resetOpenClientDegrade(clientId: number) {
  return http.post<OpenClientDetail>('/open-clients/' + clientId + '/reset-degrade').then((r) => r.data)
}

export function listOpenLogs(params?: Record<string, unknown>) {
  return http.get<OpenLogPage>('/open-logs', { params }).then((r) => r.data)
}

export function getOpenMonitorSummary() {
  return http.get<OpenMonitorSummary>('/open-monitor/summary').then((r) => r.data)
}

export function getOpenMonitorClients() {
  return http.get<OpenClientStat[]>('/open-monitor/clients').then((r) => r.data)
}

export function getOpenMonitorTimeline(hours = 24) {
  return http
    .get<OpenTimelinePoint[]>('/open-monitor/timeline', { params: { hours } })
    .then((r) => r.data)
}
