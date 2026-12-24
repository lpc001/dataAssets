<template>
  <div v-loading="loading">
    <div class="page-header">
      <div>
        <div class="page-title">开放接口</div>
        <div class="page-sub">面向驾驶舱与应用的发布数据集只读数据服务</div>
      </div>
      <div class="page-actions">
        <el-tag type="success" effect="plain">只读</el-tag>
        <el-button @click="$router.push('/open-api-docs')">接口文档</el-button>
        <el-button :loading="loading" @click="reload">刷新</el-button>
      </div>
    </div>

    <el-alert
      v-if="config && !config.token_configured"
      type="warning"
      :closable="false"
      show-icon
      title="开放接口尚未配置 Token，请在后端 .env 中设置 OPEN_API_TOKEN 并重启服务。"
      style="margin-bottom: 16px"
    />

    <div class="open-grid">
      <div class="card panel">
        <div class="panel-title">接入信息</div>
        <div class="info-row">
          <span class="info-label">服务地址</span>
          <code class="info-value">{{ config?.base_url || '—' }}</code>
          <el-button link type="primary" @click="copy(config?.base_url || '')">复制</el-button>
        </div>
        <div class="info-row">
          <span class="info-label">鉴权方式</span>
          <code class="info-value">{{ config?.auth_header || 'X-API-Key' }}: &lt;Token&gt;</code>
        </div>
        <div class="info-row">
          <span class="info-label">访问 Token</span>
          <code class="info-value token-value">{{ tokenText }}</code>
          <el-button link type="primary" @click="showToken = !showToken">
            {{ showToken ? '隐藏' : '显示' }}
          </el-button>
          <el-button link type="primary" :disabled="!config?.token_configured" @click="copy(config?.token || '')">
            复制
          </el-button>
        </div>
        <div class="hint">
          仅返回 PUBLISHED 数据集；预览实时查询 water_dw，结果附带数据集版本号。
        </div>
        <div class="quick-start">
          <div class="quick-title">快速调用</div>
          <pre class="code-block">{{ curlExample }}</pre>
        </div>
      </div>

      <div class="card panel">
        <div class="panel-title">接口清单<span class="panel-count">{{ config?.endpoints?.length || 0 }} 个</span></div>
        <div v-for="ep in config?.endpoints || []" :key="ep.method + ep.path" class="endpoint-row">
          <el-tag size="small" :type="ep.method === 'GET' ? 'info' : 'warning'" effect="plain">
            {{ ep.method }}
          </el-tag>
          <code class="endpoint-path">{{ ep.path }}</code>
          <span class="endpoint-desc">{{ ep.description }}</span>
        </div>
      </div>
    </div>

    <div class="card panel">
      <div class="panel-header">
        <div class="panel-title">已发布数据集</div>
        <span class="hint">点击“调试”加载接口数据</span>
      </div>
      <el-table :data="datasets" size="small">
        <el-table-column label="编码" width="140">
          <template #default="{ row }"><span class="mono">{{ row.dataset_code }}</span></template>
        </el-table-column>
        <el-table-column prop="dataset_name" label="名称" min-width="180" show-overflow-tooltip />
        <el-table-column prop="version" label="版本" width="80" />
        <el-table-column prop="latest_version_no" label="最新版本" width="90" />
        <el-table-column prop="indicator_count" label="指标" width="70" />
        <el-table-column label="操作" width="90" align="right">
          <template #default="{ row }">
            <el-button size="small" text type="primary" @click="selectDatasetRow(row)">调试</el-button>
          </template>
        </el-table-column>
      </el-table>
      <div v-if="!datasets.length" class="empty">暂无已发布数据集</div>
    </div>

    <div class="card panel debug-panel">
      <div class="panel-title">在线调试</div>
      <el-form label-width="90px">
        <el-form-item label="调用方">
          <el-select
            v-model="debugClientId"
            filterable
            style="width: 360px"
            placeholder="选择调试用调用方"
            @change="onDebugClientChange"
          >
            <el-option
              v-for="c in debugClients"
              :key="c.id"
              :label="c.client_code + '　' + c.client_name + (c.is_builtin ? '（内置）' : '')"
              :value="c.id"
            />
          </el-select>
          <span class="debug-hint">调试会真实产生调用日志</span>
        </el-form-item>
        <el-form-item label="数据集">
          <el-select
            v-model="selectedDatasetCode"
            filterable
            style="width: 360px"
            placeholder="选择已发布数据集"
            @change="onDatasetChange"
          >
            <el-option
              v-for="d in datasets"
              :key="d.dataset_code"
              :label="`${d.dataset_code}　${d.dataset_name}`"
              :value="d.dataset_code"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="指标">
          <el-select
            v-model="selectedIndicatorCode"
            filterable
            style="width: 360px"
            placeholder="选择指标"
            :disabled="!selectedDatasetCode"
            @change="onIndicatorChange"
          >
            <el-option
              v-for="i in datasetIndicators"
              :key="i.indicator_code"
              :label="`${i.indicator_code}　${i.indicator_name}`"
              :value="i.indicator_code"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="维度">
          <el-select
            v-model="selectedDimensions"
            multiple
            filterable
            collapse-tags
            collapse-tags-tooltip
            style="width: 520px"
            placeholder="可选；时间字段默认按月"
            :disabled="!selectedIndicatorCode"
          >
            <el-option
              v-for="f in fields"
              :key="f.column_name"
              :label="fieldLabel(f)"
              :value="f.column_name"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="返回行数">
          <el-input-number v-model="limit" :min="1" :max="100" />
        </el-form-item>
        <el-form-item>
          <el-button
            type="primary"
            :loading="previewing"
            :disabled="!selectedDatasetCode || !selectedIndicatorCode"
            @click="runPreview"
          >
            调用开放接口预览
          </el-button>
        </el-form-item>
      </el-form>

      <template v-if="preview">
        <div class="preview-meta">
          <span>{{ preview.hint }}</span>
          <span class="meta-sep">·</span>
          <span>数据集版本 {{ preview.dataset_version }}</span>
          <span class="meta-sep">·</span>
          <span>{{ preview.generated_at }}</span>
        </div>
        <el-table :data="previewRows" size="small" border max-height="360">
          <el-table-column
            v-for="col in preview.columns"
            :key="col"
            :prop="col"
            :label="col"
            min-width="120"
            show-overflow-tooltip
          />
        </el-table>
      </template>
      <div v-else class="empty">选择数据集和指标后，点击“调用开放接口预览”查看结果。</div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import http from '@/api/http'
import { getOpenClient, listOpenClients, type OpenClientOut } from '@/api/openService'

interface OpenApiConfig {
  base_url: string
  auth_header: string
  token_configured: boolean
  token: string
  docs_url?: string | null
  endpoints: { method: string; path: string; description: string }[]
}

interface DatasetSummary {
  dataset_code: string
  dataset_name: string
  version: string
  latest_version_no?: number | null
  indicator_count: number
}

interface OpenApiIndicator {
  indicator_code: string
  indicator_name: string
}

interface OpenApiField {
  column_name: string
  business_name?: string | null
  data_type?: string | null
  dimension_type: string
}

interface OpenApiPreview {
  dataset_code: string
  dataset_version: string
  indicator_code: string
  indicator_name: string
  unit?: string | null
  hint: string
  columns: string[]
  rows: (string | number | boolean | null)[][]
  generated_at: string
}

const loading = ref(false)
const config = ref<OpenApiConfig | null>(null)
const datasets = ref<DatasetSummary[]>([])
const selectedDatasetCode = ref('')
const datasetIndicators = ref<OpenApiIndicator[]>([])
const selectedIndicatorCode = ref('')
const fields = ref<OpenApiField[]>([])
const selectedDimensions = ref<string[]>([])
const limit = ref(10)
const previewing = ref(false)
const preview = ref<OpenApiPreview | null>(null)
const previewRows = ref<Record<string, unknown>[]>([])
const showToken = ref(false)
const debugClients = ref<OpenClientOut[]>([])
const debugClientId = ref<number | undefined>(undefined)
const debugKey = ref('')

const tokenText = computed(() => {
  const token = config.value?.token || ''
  if (!token) return '未配置'
  if (showToken.value) return token
  return token.length <= 10 ? token : `${token.slice(0, 8)}••••${token.slice(-4)}`
})

const curlExample = computed(() => {
  const cfg = config.value
  if (!cfg) return ''
  const token = cfg.token || '<OPEN_API_TOKEN>'
  return `curl -H "${cfg.auth_header}: ${token}" "${cfg.base_url}/datasets"`
})

function fieldLabel(field: OpenApiField) {
  const name = field.business_name ? `${field.column_name}　${field.business_name}` : field.column_name
  return field.dimension_type === 'TIME' ? `${name}（时间，默认按月）` : name
}

async function reload() {
  loading.value = true
  try {
    const [cfg, ds, clients] = await Promise.all([
      http.get('/open-api/config').then((r) => r.data),
      http.get('/datasets', { params: { status: 'PUBLISHED' } }).then((r) => r.data),
      listOpenClients(),
    ])
    config.value = cfg
    datasets.value = ds
    debugClients.value = clients
    const builtin = clients.find((c) => c.is_builtin)
    if (!debugClientId.value && builtin) {
      debugClientId.value = builtin.id
      debugKey.value = cfg.token || ''
    }
  } finally {
    loading.value = false
  }
}

async function openApiFetch(path: string, init?: RequestInit) {
  if (!config.value) throw new Error('开放接口配置尚未加载')
  const headers: Record<string, string> = { [config.value.auth_header]: debugKey.value || config.value.token }
  if (init?.body) headers['Content-Type'] = 'application/json'
  const res = await fetch(`${config.value.base_url}${path}`, { ...init, headers })
  const data = await res.json().catch(() => null)
  if (!res.ok) {
    const detail = data?.detail
    throw new Error(typeof detail === 'string' ? detail : `接口调用失败（${res.status}）`)
  }
  return data
}

function clearPreview() {
  preview.value = null
  previewRows.value = []
}

async function onDebugClientChange() {
  clearPreview()
  if (!debugClientId.value) {
    debugKey.value = ''
    return
  }
  try {
    const data = await getOpenClient(debugClientId.value)
    debugKey.value = data.api_key || ''
    ElMessage.success('已切换到调用方：' + data.client_name)
  } catch (error) {
    debugKey.value = ''
    ElMessage.error(error instanceof Error ? error.message : '加载调用方密钥失败')
  }
}

function selectDatasetRow(row: DatasetSummary) {
  selectedDatasetCode.value = row.dataset_code
  onDatasetChange()
}

async function onDatasetChange() {
  selectedIndicatorCode.value = ''
  datasetIndicators.value = []
  fields.value = []
  selectedDimensions.value = []
  clearPreview()
  if (!selectedDatasetCode.value) return
  try {
    const detail = await openApiFetch(`/datasets/${encodeURIComponent(selectedDatasetCode.value)}`)
    datasetIndicators.value = detail.indicators || []
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : '加载指标失败')
  }
}

async function onIndicatorChange() {
  fields.value = []
  selectedDimensions.value = []
  clearPreview()
  if (!selectedDatasetCode.value || !selectedIndicatorCode.value) return
  try {
    const result = await openApiFetch(
      `/datasets/${encodeURIComponent(selectedDatasetCode.value)}/indicators/${encodeURIComponent(selectedIndicatorCode.value)}/fields`,
    )
    fields.value = result.fields || []
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : '加载字段失败')
  }
}

async function runPreview() {
  if (!selectedDatasetCode.value || !selectedIndicatorCode.value) return
  previewing.value = true
  try {
    const dimensions = selectedDimensions.value.map((columnName) => {
      const field = fields.value.find((item) => item.column_name === columnName)
      return {
        column_name: columnName,
        time_grain: field?.dimension_type === 'TIME' ? 'MONTH' : null,
      }
    })
    const result: OpenApiPreview = await openApiFetch(
      `/datasets/${encodeURIComponent(selectedDatasetCode.value)}/indicators/${encodeURIComponent(selectedIndicatorCode.value)}/preview`,
      {
        method: 'POST',
        body: JSON.stringify({ dimensions, limit: limit.value }),
      },
    )
    preview.value = result
    previewRows.value = result.rows.map((row) => {
      const item: Record<string, unknown> = {}
      result.columns.forEach((column, index) => {
        item[column] = row[index]
      })
      return item
    })
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : '预览失败')
  } finally {
    previewing.value = false
  }
}

async function copy(text: string) {
  if (!text) return
  try {
    await navigator.clipboard.writeText(text)
    ElMessage.success('已复制')
  } catch {
    ElMessage.error('复制失败，请手动选择复制')
  }
}

onMounted(reload)
</script>

<style scoped>
.page-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 16px;
}
.page-title {
  font-size: 20px;
  font-weight: 700;
  color: var(--color-text);
}
.page-sub {
  margin-top: 4px;
  font-size: 13px;
  color: var(--color-text-secondary);
}
.page-actions {
  display: flex;
  align-items: center;
  gap: 10px;
}
.open-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.15fr) minmax(0, 0.85fr);
  gap: 16px;
}
.panel {
  padding: 16px 18px;
  margin-bottom: 16px;
}
.panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.panel-title {
  font-size: 14px;
  font-weight: 600;
  margin-bottom: 12px;
  color: var(--color-text);
}
.panel-count {
  margin-left: 8px;
  padding: 2px 8px;
  border-radius: 10px;
  background: var(--color-tint);
  color: var(--color-primary);
  font-size: 11px;
  font-weight: 500;
}
.panel-header .panel-title {
  margin-bottom: 12px;
}
.info-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
}
.info-label {
  flex: none;
  width: 82px;
  font-size: 13px;
  color: var(--color-text-secondary);
}
.info-value {
  flex: 1;
  min-width: 0;
  padding: 6px 8px;
  border: 1px solid var(--color-border);
  border-radius: 6px;
  background: #f7fbff;
  font-size: 12px;
  line-height: 1.5;
  word-break: break-all;
}
.token-value {
  color: var(--color-primary);
}
.hint {
  font-size: 12px;
  color: var(--color-text-secondary);
  line-height: 1.7;
}
.quick-start {
  margin-top: 14px;
}
.quick-title {
  margin-bottom: 6px;
  font-size: 12px;
  font-weight: 600;
  color: var(--color-text-secondary);
}
.code-block {
  margin: 0;
  padding: 10px 12px;
  border-radius: 8px;
  background: #0f2233;
  color: #d9f4ff;
  font-size: 12px;
  line-height: 1.7;
  white-space: pre-wrap;
  word-break: break-all;
}
.endpoint-row {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 9px 0;
  border-bottom: 1px dashed var(--color-border);
  font-size: 12px;
}
.endpoint-row:last-child {
  border-bottom: none;
}
.endpoint-path {
  color: var(--color-text);
  word-break: break-all;
}
.endpoint-desc {
  color: var(--color-text-secondary);
  line-height: 1.6;
}
.debug-panel {
  margin-top: 4px;
}
.debug-hint {
  margin-left: 10px;
  font-size: 12px;
  color: var(--color-text-secondary);
}
:deep(.el-table th.el-table__cell) {
  background: #f8fbff;
  color: var(--color-text-secondary);
  font-weight: 600;
  height: 44px;
}
:deep(.el-table td.el-table__cell) {
  height: 48px;
  vertical-align: middle;
}
.preview-meta {
  margin: 4px 0 10px;
  color: var(--color-text-secondary);
  font-size: 12px;
}
.meta-sep {
  margin: 0 6px;
  color: var(--color-border);
}
.empty {
  padding: 18px 0 6px;
  color: var(--color-text-secondary);
  font-size: 13px;
}
.mono {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
}
@media (max-width: 1000px) {
  .open-grid {
    grid-template-columns: 1fr;
  }
  .info-row {
    flex-wrap: wrap;
  }
  .info-value {
    flex-basis: 100%;
    order: 3;
  }
}
</style>
