import http from './http'

export interface Dataset {
  id: number
  dataset_code: string
  dataset_name: string
  domain_code: string | null
  business_theme: string | null
  business_goal: string | null
  description: string | null
  grain: string | null
  version: string
  status: string
  quality_status: string | null
  quality_evidence: string | null
  source_model_version: string | null
  application_pages: string | null
  owner_name: string | null
  asset_count: number
  indicator_count: number
  caliber_count: number
  created_at: string | null
  updated_at: string | null
}

export interface DatasetAsset {
  id: number
  asset_id: number
  asset_code: string | null
  asset_name: string
  table_name: string | null
  group_type: string | null
  domain_code: string | null
  status: string | null
}

export interface DatasetIndicator {
  id: number
  indicator_id: number
  indicator_code: string
  indicator_name: string
  theme: string | null
  unit: string | null
  status: string | null
  caliber_id: number | null
}

export interface DatasetCaliber {
  id: number
  caliber_id: number
  caliber_code: string
  caliber_name: string
  value_type: string | null
  apply_layer: string | null
  caliber_kind: string | null
  status: string | null
}

export interface DatasetDetail extends Dataset {
  assets: DatasetAsset[]
  indicators: DatasetIndicator[]
  calibers: DatasetCaliber[]
}

export function listDatasets(params: Record<string, unknown> = {}) {
  return http.get('/datasets', { params }).then((r) => r.data as Dataset[])
}

export function getDataset(id: number) {
  return http.get(`/datasets/${id}`).then((r) => r.data as DatasetDetail)
}
