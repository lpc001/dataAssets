<template>
  <div v-loading="loading">
    <div class="page-header">
      <div>
        <div class="page-title">调用日志</div>
        <div class="page-sub">查看每次开放接口调用，定位鉴权、授权、限流、并发、降级及联调问题</div>
      </div>
      <div class="page-actions">
        <el-button :loading="loading" @click="load">刷新</el-button>
        <el-button type="primary" plain @click="$router.push('/open-monitor')">查看调用监控</el-button>
      </div>
    </div>

    <div class="card panel">
      <div class="filter-bar">
        <el-select v-model="filters.client_id" clearable filterable placeholder="全部调用方" style="width: 210px" @change="search">
          <el-option v-for="c in clients" :key="c.id" :label="c.client_code + '　' + c.client_name" :value="c.id" />
        </el-select>
        <el-select v-model="filters.success" clearable placeholder="全部结果" style="width: 120px" @change="search">
          <el-option label="成功" value="true" />
          <el-option label="失败" value="false" />
        </el-select>
        <el-select v-model="filters.error_code" clearable placeholder="全部错误码" style="width: 190px" @change="search">
          <el-option v-for="item in errorOptions" :key="item.value" :label="item.label" :value="item.value" />
        </el-select>
        <el-input v-model="filters.keyword" clearable placeholder="Request ID / 路径 / 错误信息" style="width: 260px" @keyup.enter="search" />
        <el-button type="primary" plain @click="search">查询</el-button>
      </div>

      <el-table :data="logs" size="small" row-key="id">
        <el-table-column type="expand">
          <template #default="{ row }">
            <div class="log-detail">
              <div class="detail-row">
                <span class="detail-label">Request ID</span>
                <code>{{ row.request_id }}</code>
                <el-button link type="primary" @click="copy(row.request_id)">复制</el-button>
              </div>
              <div class="detail-row">
                <span class="detail-label">请求</span>
                <code>{{ row.method }} {{ row.path }}</code>
              </div>
              <div class="detail-row" v-if="row.endpoint">
                <span class="detail-label">接口标识</span>
                <code>{{ row.endpoint }}</code>
              </div>
              <div class="detail-row" v-if="row.request_payload">
                <span class="detail-label">请求参数</span>
                <pre class="payload">{{ prettyPayload(row.request_payload) }}</pre>
              </div>
              <div class="detail-row" v-if="row.error_message">
                <span class="detail-label">错误信息</span>
                <span class="error-text">{{ row.error_message }}</span>
              </div>
              <div class="detail-row">
                <span class="detail-label">客户端</span>
                <span>{{ row.client_ip || '—' }}　{{ row.user_agent || '' }}</span>
              </div>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="调用时间" width="160" align="center">
          <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="调用方" min-width="160">
          <template #default="{ row }">
            <div class="client-name">{{ row.client_name || '未知调用方' }}</div>
            <div class="client-code">{{ row.client_code || '—' }}</div>
          </template>
        </el-table-column>
        <el-table-column label="请求" min-width="230">
          <template #default="{ row }">
            <div class="request-line">
              <el-tag size="small" :type="row.method === 'GET' ? 'info' : 'warning'" effect="plain">{{ row.method }}</el-tag>
              <code class="request-path">{{ row.endpoint || row.path }}</code>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="数据集 / 指标" min-width="170">
          <template #default="{ row }">
            <div>{{ row.dataset_code || '—' }}</div>
            <div v-if="row.indicator_code" class="muted">{{ row.indicator_code }}</div>
          </template>
        </el-table-column>
        <el-table-column label="结果" width="170" align="center">
          <template #default="{ row }">
            <div class="result-cell">
              <el-tag :type="statusType(row)" effect="plain">{{ row.status_code }}</el-tag>
              <span v-if="row.error_code" class="error-code">{{ errorLabel(row.error_code) }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="耗时" width="90" align="center">
          <template #default="{ row }">{{ row.duration_ms }} ms</template>
        </el-table-column>
        <el-table-column label="返回行数" width="90" align="center">
          <template #default="{ row }">{{ row.response_rows ?? '—' }}</template>
        </el-table-column>
        <el-table-column label="Request ID" width="140" align="center">
          <template #default="{ row }">
            <code class="trace-id">{{ row.request_id.slice(0, 12) }}…</code>
          </template>
        </el-table-column>
      </el-table>
      <div v-if="!logs.length" class="empty">暂无调用日志。</div>
      <div class="pager">
        <el-pagination
          v-model:current-page="page"
          v-model:page-size="pageSize"
          :total="total"
          :page-sizes="[10, 20, 50, 100]"
          layout="total, sizes, prev, pager, next"
          background
          @current-change="load"
          @size-change="search"
        />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { listOpenClients, listOpenLogs, type OpenCallLog, type OpenClientOut } from '@/api/openService'

const loading = ref(false)
const logs = ref<OpenCallLog[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const clients = ref<OpenClientOut[]>([])
const filters = reactive({
  client_id: undefined as number | undefined,
  success: '',
  error_code: '',
  keyword: '',
})

const errorOptions = [
  { value: 'UNAUTHORIZED', label: '401 鉴权失败' },
  { value: 'CLIENT_DISABLED', label: '403 调用方停用' },
  { value: 'FORBIDDEN', label: '403 未授权数据集' },
  { value: 'RATE_LIMITED', label: '429 限流拒绝' },
  { value: 'CONCURRENCY_LIMITED', label: '429 并发拒绝' },
  { value: 'AUTO_DEGRADED', label: '503 自动降级' },
  { value: 'BAD_REQUEST', label: '400 参数错误' },
  { value: 'NOT_FOUND', label: '404 资源不存在' },
  { value: 'UPSTREAM_ERROR', label: '502 上游错误' },
]

function errorLabel(code: string) {
  return errorOptions.find((x) => x.value === code)?.label || code
}

function statusType(row: OpenCallLog) {
  if (row.status_code < 300) return 'success'
  if (row.status_code === 429) return 'warning'
  return 'danger'
}

function formatTime(value?: string | null) {
  if (!value) return '—'
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return value
  return d.toLocaleString('zh-CN', { hour12: false })
}

function prettyPayload(value: string) {
  try {
    return JSON.stringify(JSON.parse(value), null, 2)
  } catch {
    return value
  }
}

async function load() {
  loading.value = true
  try {
    const params: Record<string, unknown> = {
      page: page.value,
      page_size: pageSize.value,
    }
    if (filters.client_id) params.client_id = filters.client_id
    if (filters.success !== '') params.success = filters.success === 'true'
    if (filters.error_code) params.error_code = filters.error_code
    if (filters.keyword) params.keyword = filters.keyword
    const data = await listOpenLogs(params)
    logs.value = data.items
    total.value = data.total
  } finally {
    loading.value = false
  }
}

function search() {
  page.value = 1
  void load()
}

async function copy(text: string) {
  try {
    await navigator.clipboard.writeText(text)
    ElMessage.success('已复制 Request ID')
  } catch {
    ElMessage.error('复制失败，请手动复制')
  }
}

onMounted(async () => {
  clients.value = await listOpenClients()
  await load()
})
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
  gap: 10px;
}
.panel {
  padding: 16px 18px;
}
.filter-bar {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 14px;
  flex-wrap: wrap;
}
.client-name {
  font-weight: 600;
  color: var(--color-text);
}
.client-code {
  font-size: 12px;
  color: var(--color-text-secondary);
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
}
.request-line {
  display: flex;
  align-items: center;
  gap: 6px;
}
.request-path {
  font-size: 12px;
  color: var(--color-text);
  word-break: break-all;
}
.trace-id {
  font-size: 12px;
  color: var(--color-text-secondary);
}
.result-cell {
  display: inline-flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
  line-height: 1.3;
}
.error-code {
  font-size: 11px;
  color: #b45309;
  white-space: nowrap;
}
:deep(.el-table th.el-table__cell) {
  background: #f8fbff;
  color: var(--color-text-secondary);
  font-weight: 600;
  height: 44px;
}
:deep(.el-table td.el-table__cell) {
  height: 56px;
  vertical-align: middle;
}
:deep(.el-table .cell) {
  display: flex;
  align-items: center;
  justify-content: flex-start;
}
:deep(.el-table th.el-table__cell.is-center .cell),
:deep(.el-table td.el-table__cell.is-center .cell) {
  justify-content: center;
}
:deep(.el-table th.el-table__cell.is-right .cell),
:deep(.el-table td.el-table__cell.is-right .cell) {
  justify-content: flex-end;
}
.muted {
  color: var(--color-text-secondary);
  font-size: 12px;
}
.empty {
  padding: 20px 0 6px;
  color: var(--color-text-secondary);
  font-size: 13px;
}
.pager {
  display: flex;
  justify-content: flex-end;
  margin-top: 14px;
}
.log-detail {
  padding: 8px 16px 8px 56px;
  background: #f8fbff;
  border-radius: 8px;
}
.detail-row {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  margin: 6px 0;
  font-size: 12px;
  line-height: 1.7;
}
.detail-label {
  flex: none;
  width: 76px;
  color: var(--color-text-secondary);
}
.payload {
  margin: 0;
  padding: 8px 10px;
  max-width: 720px;
  overflow: auto;
  border-radius: 6px;
  background: #0f2233;
  color: #d9f4ff;
  font-size: 12px;
}
.error-text {
  color: #b45309;
}
code {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 12px;
}
</style>
