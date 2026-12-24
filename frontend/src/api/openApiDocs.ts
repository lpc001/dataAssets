import http from '@/api/http'

export interface OpenApiParamDoc {
  name: string
  location: string
  required: boolean
  type: string
  description: string
  example?: string | null
}

export interface OpenApiFieldDoc {
  name: string
  type: string
  description: string
}

export interface OpenApiErrorDoc {
  status: number
  code: string
  description: string
}

export interface OpenApiEndpointDoc {
  id: string
  method: string
  path: string
  title: string
  description: string
  response_type: string
  auth_required: boolean
  headers: OpenApiParamDoc[]
  path_params: OpenApiParamDoc[]
  query_params: OpenApiParamDoc[]
  body_fields: OpenApiParamDoc[]
  request_example?: string | null
  response_fields: OpenApiFieldDoc[]
  response_example?: string | null
  error_codes: OpenApiErrorDoc[]
  notes: string[]
}

export interface OpenApiCatalog {
  base_url: string
  auth_header: string
  token_configured: boolean
  endpoint_count: number
  endpoints: OpenApiEndpointDoc[]
  generated_at: string
}

export function getOpenApiCatalog() {
  return http.get<OpenApiCatalog>('/open-api/catalog').then((r) => r.data)
}
