<template>
  <div v-loading="loading">
    <div class="page-header">
      <div>
        <div class="page-title">调用方与授权</div>
        <div class="page-sub">注册调用方、分配 API Key、授权数据集，并配置限流、并发与自动降级策略</div>
      </div>
      <div class="page-actions">
        <el-button :loading="loading" @click="load">刷新</el-button>
        <el-button type="primary" @click="openCreate">新建调用方</el-button>
      </div>
    </div>

    <div class="stat-grid">
      <div class="stat-card">
        <div class="stat-label">调用方总数</div>
        <div class="stat-value">{{ clients.length }}</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">启用中</div>
        <div class="stat-value success">{{ activeCount }}</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">降级中</div>
        <div class="stat-value danger">{{ degradedCount }}</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">授权关系 / 发布数据集</div>
        <div class="stat-value">{{ authorizedTotal }} / {{ datasets.length }}</div>
      </div>
    </div>

    <div class="card panel">
      <div class="filter-bar">
        <el-input v-model="filters.keyword" clearable placeholder="搜索调用方编码 / 名称" style="width: 260px" @keyup.enter="load" />
        <el-select v-model="filters.status" clearable placeholder="全部状态" style="width: 140px" @change="load">
          <el-option label="启用" value="ACTIVE" />
          <el-option label="停用" value="DISABLED" />
        </el-select>
        <el-button type="primary" plain @click="load">查询</el-button>
        <span class="hint">API Key 仅用于调用开放接口，请妥善保管</span>
      </div>

      <el-table :data="clients" size="small">
        <el-table-column label="调用方" min-width="220">
          <template #default="{ row }">
            <div class="client-cell">
              <div class="client-name">{{ row.client_name }}</div>
              <div class="client-code">{{ row.client_code }}</div>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="130" align="center">
          <template #default="{ row }">
            <div class="status-cell">
              <el-tag :type="row.status === 'ACTIVE' ? 'success' : 'info'" effect="plain">
                {{ row.status === 'ACTIVE' ? '启用' : '停用' }}
              </el-tag>
              <el-tag v-if="row.is_builtin" size="small" type="warning" effect="plain">内置</el-tag>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="API Key 前缀" width="140" align="center">
          <template #default="{ row }"><code class="mono">{{ row.api_key_prefix }}…</code></template>
        </el-table-column>
        <el-table-column label="授权数据集" width="100" align="center">
          <template #default="{ row }"><span class="count-chip">{{ row.authorized_dataset_count }}</span></template>
        </el-table-column>
        <el-table-column label="限流 / 并发" width="160" align="center">
          <template #default="{ row }">
            <div class="limit-cell">
              <span>{{ row.rate_limit_qpm }} 次/分</span>
              <span class="sep">·</span>
              <span>{{ row.concurrency_limit }} 并发</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="保护状态" width="110" align="center">
          <template #default="{ row }">
            <el-tag v-if="isDegraded(row)" type="danger" effect="plain">降级中</el-tag>
            <span v-else class="muted">正常</span>
          </template>
        </el-table-column>
        <el-table-column label="最近调用" width="130" align="center">
          <template #default="{ row }">{{ formatShortTime(row.last_used_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="230" align="center">
          <template #default="{ row }">
            <div class="action-cell">
              <el-button link type="primary" @click="openDetail(row)">查看</el-button>
              <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
              <el-button link type="primary" :disabled="row.is_builtin" @click="openAuthorize(row)">授权</el-button>
              <el-dropdown trigger="click" @command="(cmd: string) => handleMore(cmd, row)">
                <el-button link type="primary">更多</el-button>
                <template #dropdown>
                  <el-dropdown-menu>
                    <el-dropdown-item command="rotate">轮换 API Key</el-dropdown-item>
                    <el-dropdown-item command="reset" :disabled="!isDegraded(row)">重置降级</el-dropdown-item>
                    <el-dropdown-item command="status" :disabled="row.is_builtin">{{ row.status === 'ACTIVE' ? '停用调用方' : '启用调用方' }}</el-dropdown-item>
                  </el-dropdown-menu>
                </template>
              </el-dropdown>
            </div>
          </template>
        </el-table-column>
      </el-table>
      <div v-if="!clients.length" class="empty">暂无调用方，点击右上角“新建调用方”注册。</div>
    </div>

    <!-- 新建 / 编辑 -->
    <el-dialog v-model="formVisible" :title="editingId ? '编辑调用方' : '新建调用方'" width="680px" destroy-on-close>
      <el-form :model="form" label-width="128px">
        <el-form-item label="调用方名称" required>
          <el-input v-model="form.client_name" maxlength="128" placeholder="例如：智慧水务驾驶舱" />
        </el-form-item>
        <el-form-item label="调用方编码" v-if="!editingId">
          <el-input v-model="form.client_code" maxlength="32" placeholder="留空自动生成，例如 CLI0001" />
        </el-form-item>
        <el-form-item label="责任人 / 联系人">
          <div class="two-col">
            <el-input v-model="form.owner_name" placeholder="责任人" />
            <el-input v-model="form.contact" placeholder="联系方式" />
          </div>
        </el-form-item>
        <el-form-item label="说明">
          <el-input v-model="form.description" type="textarea" :rows="2" placeholder="调用方用途、对接系统等" />
        </el-form-item>
        <el-divider content-position="left">保护策略</el-divider>
        <el-form-item label="每分钟限流">
          <el-input-number v-model="form.rate_limit_qpm" :min="1" :max="100000" controls-position="right" />
          <span class="unit">次 / 分钟</span>
        </el-form-item>
        <el-form-item label="最大并发数">
          <el-input-number v-model="form.concurrency_limit" :min="1" :max="1000" controls-position="right" />
          <span class="unit">个请求</span>
        </el-form-item>
        <el-form-item label="降级触发次数">
          <el-input-number v-model="form.violation_threshold" :min="1" :max="10000" controls-position="right" />
          <span class="unit">60 秒内限流/并发违规次数</span>
        </el-form-item>
        <el-form-item label="降级持续">
          <el-input-number v-model="form.degrade_seconds" :min="1" :max="86400" controls-position="right" />
          <span class="unit">秒（降级期间仅禁止预览接口）</span>
        </el-form-item>
        <el-form-item label="授权数据集" v-if="!editingId">
          <el-select v-model="form.dataset_ids" multiple collapse-tags collapse-tags-tooltip placeholder="选择已发布数据集" style="width: 100%">
            <el-option v-for="d in datasets" :key="d.id" :label="d.dataset_code + '　' + d.dataset_name" :value="d.id" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="formVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitForm">保存</el-button>
      </template>
    </el-dialog>

    <!-- 授权 -->
    <el-dialog v-model="authVisible" title="授权数据集" width="640px">
      <el-alert v-if="authClient?.is_builtin" type="info" :closable="false" show-icon title="内置调用方默认拥有全部已发布数据集授权" style="margin-bottom: 14px" />
      <div class="auth-target">{{ authClient?.client_name }} <code>{{ authClient?.client_code }}</code></div>
      <el-checkbox-group v-model="authDatasetIds" class="dataset-checks">
        <el-checkbox v-for="d in datasets" :key="d.id" :value="d.id" border>
          {{ d.dataset_code }}　{{ d.dataset_name }}
        </el-checkbox>
      </el-checkbox-group>
      <template #footer>
        <el-button @click="authVisible = false">取消</el-button>
        <el-button type="primary" :loading="authSaving" :disabled="authClient?.is_builtin" @click="submitAuth">保存授权</el-button>
      </template>
    </el-dialog>

    <!-- 详情 -->
    <el-dialog v-model="detailVisible" title="调用方详情" width="680px">
      <template v-if="detail">
        <div class="detail-head">
          <div>
            <div class="detail-name">{{ detail.client_name }}</div>
            <div class="muted">{{ detail.client_code }} · {{ detail.is_builtin ? '内置调用方' : '注册调用方' }}</div>
          </div>
          <el-tag :type="detail.status === 'ACTIVE' ? 'success' : 'info'" effect="plain">{{ detail.status === 'ACTIVE' ? '启用' : '停用' }}</el-tag>
        </div>
        <div class="detail-row">
          <span class="detail-label">API Key</span>
          <code class="key-box">{{ showKey ? (detail.api_key || '—') : maskKey(detail.api_key) }}</code>
          <el-button link type="primary" @click="showKey = !showKey">{{ showKey ? '隐藏' : '显示' }}</el-button>
          <el-button link type="primary" :disabled="!detail.api_key" @click="copy(detail.api_key || '')">复制</el-button>
        </div>
        <div class="detail-grid">
          <div><span class="muted">每分钟限流</span><b>{{ detail.rate_limit_qpm }} 次</b></div>
          <div><span class="muted">最大并发</span><b>{{ detail.concurrency_limit }}</b></div>
          <div><span class="muted">降级阈值</span><b>60 秒内 {{ detail.violation_threshold }} 次</b></div>
          <div><span class="muted">降级持续</span><b>{{ detail.degrade_seconds }} 秒</b></div>
          <div><span class="muted">最近调用</span><b>{{ formatTime(detail.last_used_at) }}</b></div>
          <div><span class="muted">保护状态</span><b>{{ isDegraded(detail) ? '降级中' : '正常' }}</b></div>
        </div>
        <div v-if="isDegraded(detail)" class="degrade-box">
          降级原因：{{ detail.degrade_reason || '保护性降级' }}；预计恢复：{{ formatTime(detail.degraded_until) }}
          <el-button link type="primary" @click="resetDegrade(detail)">立即重置</el-button>
        </div>
        <div class="detail-label" style="margin-top: 16px">已授权数据集</div>
        <div class="auth-tags">
          <el-tag v-for="d in detail.authorized_datasets" :key="d.dataset_id" type="info" effect="plain">{{ d.dataset_code }} {{ d.dataset_name }}</el-tag>
          <span v-if="!detail.authorized_datasets.length" class="muted">暂未授权数据集</span>
        </div>
        <div v-if="detail.description" class="detail-desc">{{ detail.description }}</div>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import http from '@/api/http'
import {
  createOpenClient,
  getOpenClient,
  listOpenClients,
  resetOpenClientDegrade,
  rotateOpenClientKey,
  setOpenClientDatasets,
  updateOpenClient,
} from '@/api/openService'
import type { OpenClientDetail, OpenClientOut, OpenClientPayload } from '@/api/openService'

interface DatasetOption {
  id: number
  dataset_code: string
  dataset_name: string
  status: string
}

const loading = ref(false)
const saving = ref(false)
const clients = ref<OpenClientOut[]>([])
const datasets = ref<DatasetOption[]>([])
const filters = reactive({ keyword: '', status: '' })

const formVisible = ref(false)
const editingId = ref<number | null>(null)
const form = reactive({
  client_name: '',
  client_code: '',
  description: '',
  contact: '',
  owner_name: '',
  rate_limit_qpm: 60,
  concurrency_limit: 5,
  violation_threshold: 5,
  degrade_seconds: 60,
  dataset_ids: [] as number[],
})

const authVisible = ref(false)
const authSaving = ref(false)
const authClient = ref<OpenClientOut | null>(null)
const authDatasetIds = ref<number[]>([])

const detailVisible = ref(false)
const detail = ref<OpenClientDetail | null>(null)
const showKey = ref(false)

const activeCount = computed(() => clients.value.filter((x) => x.status === 'ACTIVE').length)
const degradedCount = computed(() => clients.value.filter((x) => isDegraded(x)).length)
const authorizedTotal = computed(() =>
  clients.value.reduce((sum, c) => sum + c.authorized_dataset_count, 0),
)

function isDegraded(row: { degraded_until?: string | null }) {
  return !!row.degraded_until && new Date(row.degraded_until).getTime() > Date.now()
}

function formatTime(value?: string | null) {
  if (!value) return '—'
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return value
  return d.toLocaleString('zh-CN', { hour12: false })
}

function formatShortTime(value?: string | null) {
  if (!value) return '—'
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return value
  const pad = (n: number) => String(n).padStart(2, '0')
  return pad(d.getMonth() + 1) + '-' + pad(d.getDate()) + ' ' + pad(d.getHours()) + ':' + pad(d.getMinutes())
}

function maskKey(key?: string | null) {
  if (!key) return '—'
  return key.length <= 10 ? key : key.slice(0, 8) + '••••' + key.slice(-4)
}

async function load() {
  loading.value = true
  try {
    const params: Record<string, string> = {}
    if (filters.keyword) params.keyword = filters.keyword
    if (filters.status) params.status = filters.status
    const [clientRows, datasetRows] = await Promise.all([
      listOpenClients(params),
      http.get('/datasets', { params: { status: 'PUBLISHED' } }).then((r) => r.data as DatasetOption[]),
    ])
    clients.value = clientRows
    datasets.value = datasetRows
  } finally {
    loading.value = false
  }
}

function resetForm() {
  form.client_name = ''
  form.client_code = ''
  form.description = ''
  form.contact = ''
  form.owner_name = ''
  form.rate_limit_qpm = 60
  form.concurrency_limit = 5
  form.violation_threshold = 5
  form.degrade_seconds = 60
  form.dataset_ids = []
}

function openCreate() {
  editingId.value = null
  resetForm()
  formVisible.value = true
}

async function openEdit(row: OpenClientOut) {
  const data = await getOpenClient(row.id)
  editingId.value = row.id
  form.client_name = data.client_name
  form.client_code = data.client_code
  form.description = data.description || ''
  form.contact = data.contact || ''
  form.owner_name = data.owner_name || ''
  form.rate_limit_qpm = data.rate_limit_qpm
  form.concurrency_limit = data.concurrency_limit
  form.violation_threshold = data.violation_threshold
  form.degrade_seconds = data.degrade_seconds
  formVisible.value = true
}

async function submitForm() {
  if (!form.client_name.trim()) {
    ElMessage.warning('请填写调用方名称')
    return
  }
  saving.value = true
  try {
    if (editingId.value) {
      await updateOpenClient(editingId.value, {
        client_name: form.client_name.trim(),
        description: form.description || null,
        contact: form.contact || null,
        owner_name: form.owner_name || null,
        rate_limit_qpm: form.rate_limit_qpm,
        concurrency_limit: form.concurrency_limit,
        violation_threshold: form.violation_threshold,
        degrade_seconds: form.degrade_seconds,
      })
      ElMessage.success('调用方已更新')
    } else {
      const payload: OpenClientPayload = {
        client_name: form.client_name.trim(),
        client_code: form.client_code.trim() || null,
        description: form.description || null,
        contact: form.contact || null,
        owner_name: form.owner_name || null,
        rate_limit_qpm: form.rate_limit_qpm,
        concurrency_limit: form.concurrency_limit,
        violation_threshold: form.violation_threshold,
        degrade_seconds: form.degrade_seconds,
        dataset_ids: form.dataset_ids,
      }
      const created = await createOpenClient(payload)
      detail.value = created
      showKey.value = true
      detailVisible.value = true
      ElMessage.success('调用方已创建，请保存 API Key')
    }
    formVisible.value = false
    await load()
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : '保存失败')
  } finally {
    saving.value = false
  }
}

function openAuthorize(row: OpenClientOut) {
  if (row.is_builtin) return
  void (async () => {
    const data = await getOpenClient(row.id)
    authClient.value = data
    authDatasetIds.value = data.authorized_datasets.map((d) => d.dataset_id)
    authVisible.value = true
  })()
}

async function submitAuth() {
  if (!authClient.value) return
  authSaving.value = true
  try {
    const data = await setOpenClientDatasets(authClient.value.id, authDatasetIds.value)
    authClient.value = data
    authVisible.value = false
    ElMessage.success('授权已保存')
    await load()
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : '保存授权失败')
  } finally {
    authSaving.value = false
  }
}

async function openDetail(row: OpenClientOut) {
  detail.value = await getOpenClient(row.id)
  showKey.value = false
  detailVisible.value = true
}

async function handleMore(command: string, row: OpenClientOut) {
  if (command === 'rotate') {
    try {
      await ElMessageBox.confirm('轮换后旧 API Key 立即失效，调用方需要更新 Key。是否继续？', '轮换 API Key', { type: 'warning' })
    } catch {
      return
    }
    try {
      const data = await rotateOpenClientKey(row.id)
      detail.value = data
      showKey.value = true
      detailVisible.value = true
      ElMessage.success('API Key 已轮换')
      await load()
    } catch (error) {
      ElMessage.error(error instanceof Error ? error.message : '轮换失败')
    }
    return
  }
  if (command === 'status') {
    const next = row.status === 'ACTIVE' ? 'DISABLED' : 'ACTIVE'
    try {
      await ElMessageBox.confirm(next === 'DISABLED' ? '停用后调用方将无法访问开放接口。是否继续？' : '确认重新启用该调用方？', '调用方状态', { type: 'warning' })
    } catch {
      return
    }
    try {
      await updateOpenClient(row.id, { status: next })
      ElMessage.success(next === 'ACTIVE' ? '已启用' : '已停用')
      await load()
    } catch (error) {
      ElMessage.error(error instanceof Error ? error.message : '操作失败')
    }
    return
  }
  if (command === 'reset') {
    await resetDegrade(row)
  }
}

async function resetDegrade(row: OpenClientOut | OpenClientDetail) {
  try {
    const data = await resetOpenClientDegrade(row.id)
    ElMessage.success('降级状态已重置')
    if (detailVisible.value) detail.value = data
    await load()
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : '重置失败')
  }
}

async function copy(text: string) {
  if (!text) return
  try {
    await navigator.clipboard.writeText(text)
    ElMessage.success('已复制')
  } catch {
    ElMessage.error('复制失败，请手动复制')
  }
}

onMounted(load)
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
.stat-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
  margin-bottom: 16px;
}
.stat-card {
  padding: 14px 16px;
  border: 1px solid var(--color-border);
  border-radius: 10px;
  background: var(--color-surface);
}
.stat-label {
  font-size: 12px;
  color: var(--color-text-secondary);
}
.stat-value {
  margin-top: 6px;
  font-size: 24px;
  font-weight: 700;
  color: var(--color-text);
}
.stat-value.success {
  color: #2f9e6b;
}
.stat-value.danger {
  color: #d9534f;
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
.hint {
  margin-left: auto;
  font-size: 12px;
  color: var(--color-text-secondary);
}
.client-cell {
  line-height: 1.4;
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
.mono {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 12px;
}
.status-cell {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  white-space: nowrap;
}
.count-chip {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 26px;
  height: 24px;
  padding: 0 8px;
  border-radius: 12px;
  background: var(--color-tint);
  color: var(--color-primary);
  font-size: 12px;
  font-weight: 600;
}
.limit-cell {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  white-space: nowrap;
}
.action-cell {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  white-space: nowrap;
  gap: 2px;
}
.action-cell :deep(.el-button + .el-button) {
  margin-left: 8px;
}
.sep {
  margin: 0 4px;
  color: var(--color-border);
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
.unit {
  margin-left: 10px;
  color: var(--color-text-secondary);
  font-size: 12px;
}
.two-col {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
  width: 100%;
}
.auth-target {
  margin-bottom: 12px;
  font-weight: 600;
}
.auth-target code {
  margin-left: 8px;
  font-weight: 400;
  color: var(--color-text-secondary);
}
.dataset-checks {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.detail-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 16px;
}
.detail-name {
  font-size: 17px;
  font-weight: 700;
}
.detail-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 14px;
}
.detail-label {
  font-size: 12px;
  color: var(--color-text-secondary);
}
.key-box {
  flex: 1;
  padding: 6px 10px;
  border: 1px solid var(--color-border);
  border-radius: 6px;
  background: #f7fbff;
  font-size: 12px;
  word-break: break-all;
}
.detail-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px 16px;
  margin-bottom: 10px;
}
.detail-grid > div {
  display: flex;
  flex-direction: column;
  gap: 3px;
  font-size: 13px;
}
.degrade-box {
  margin: 10px 0;
  padding: 10px 12px;
  border-radius: 8px;
  background: #fff4f4;
  color: #a94442;
  font-size: 12px;
}
.auth-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 8px;
}
.detail-desc {
  margin-top: 12px;
  color: var(--color-text-secondary);
  font-size: 13px;
  line-height: 1.7;
}
@media (max-width: 1100px) {
  .stat-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .hint {
    display: none;
  }
}
</style>
