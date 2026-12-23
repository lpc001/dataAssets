<template>
  <div>
    <div class="page-header">
      <div>
        <div class="page-title">主题数据集</div>
        <div class="page-sub">
          围绕业务主题组织标准模型资产、指标口径与质量证据，作为标准模型到驾驶舱应用的中间层
        </div>
      </div>
      <div class="page-actions">
        <el-button :loading="loading" @click="reload">刷新</el-button>
        <el-button type="primary" @click="goCreate">新建数据集</el-button>
      </div>
    </div>

    <div class="summary-row">
      <div class="summary-card">
        <span class="summary-label">主题数据集</span>
        <strong>{{ rows.length }}</strong>
        <span class="summary-hint">个</span>
      </div>
      <div class="summary-card">
        <span class="summary-label">已发布 / 草稿</span>
        <strong>{{ publishedCount }} / {{ draftCount }}</strong>
      </div>
      <div class="summary-card">
        <span class="summary-label">指标引用</span>
        <strong>{{ indicatorRefs }}</strong>
        <span class="summary-hint">项次</span>
      </div>
      <div class="summary-card">
        <span class="summary-label">口径引用</span>
        <strong>{{ caliberRefs }}</strong>
        <span class="summary-hint">条次</span>
      </div>
    </div>

    <div class="card table-card">
      <div class="filters">
        <el-select v-model="filters.domain_code" placeholder="全部数据域" clearable style="width: 160px" @change="reload">
          <el-option v-for="d in domains" :key="d.domain_code" :label="d.domain_name" :value="d.domain_code" />
        </el-select>
        <el-select v-model="filters.status" placeholder="全部状态" clearable style="width: 130px" @change="reload">
          <el-option label="草稿" value="DRAFT" />
          <el-option label="已发布" value="PUBLISHED" />
          <el-option label="已废止" value="RETIRED" />
        </el-select>
        <el-input
          v-model="filters.keyword"
          placeholder="编码 / 名称 / 业务主题"
          clearable
          style="width: 240px"
          @keyup.enter="reload"
        />
        <el-button type="primary" @click="reload">查询</el-button>
      </div>

      <el-table :data="rows" v-loading="loading" empty-text="暂无主题数据集，点击右上角新建" @row-click="openDetail">
        <el-table-column label="数据集编码" width="130">
          <template #default="{ row }"><span class="mono">{{ row.dataset_code }}</span></template>
        </el-table-column>
        <el-table-column label="数据集名称" min-width="180">
          <template #default="{ row }">
            <div class="name-cell">
              <span>{{ row.dataset_name }}</span>
              <span class="version">{{ row.version }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="业务主题" min-width="150">
          <template #default="{ row }">{{ row.business_theme || '—' }}</template>
        </el-table-column>
        <el-table-column label="数据域" width="110">
          <template #default="{ row }">{{ domainName(row.domain_code) }}</template>
        </el-table-column>
        <el-table-column label="引用构成" width="190">
          <template #default="{ row }">
            <span class="ref-count">资产 {{ row.asset_count }}</span>
            <span class="dot">·</span>
            <span class="ref-count">指标 {{ row.indicator_count }}</span>
            <span class="dot">·</span>
            <span class="ref-count">口径 {{ row.caliber_count }}</span>
          </template>
        </el-table-column>
        <el-table-column label="质量状态" width="130">
          <template #default="{ row }">
            <el-tag v-if="row.quality_status" size="small" type="success" effect="plain">{{ row.quality_status }}</el-tag>
            <span v-else class="muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="96">
          <template #default="{ row }">
            <el-tag size="small" :type="statusType(row.status)">{{ statusLabel(row.status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="190" align="right">
          <template #default="{ row }">
            <el-button size="small" text type="primary" @click.stop="openDetail(row)">查看</el-button>
            <el-button size="small" text @click.stop="goEdit(row)">编辑</el-button>
            <el-button size="small" text type="danger" @click.stop="confirmDelete(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <el-drawer v-model="drawer" :title="detail?.dataset_name || '主题数据集'" size="760px">
      <div v-loading="detailLoading" class="detail-body">
        <template v-if="detail">
          <div class="detail-head">
            <span class="mono">{{ detail.dataset_code }}</span>
            <el-tag size="small" effect="plain">{{ domainName(detail.domain_code) }}</el-tag>
            <el-tag size="small" effect="plain">{{ detail.version }}</el-tag>
            <el-tag size="small" :type="statusType(detail.status)">{{ statusLabel(detail.status) }}</el-tag>
            <div class="detail-actions">
              <el-button size="small" @click="goEdit(detail)">编辑</el-button>
              <el-button v-if="detail.status === 'DRAFT'" size="small" type="success" @click="onPublish(detail)">
                发布
              </el-button>
              <el-button v-if="detail.status === 'PUBLISHED'" size="small" type="warning" @click="onRetire(detail)">
                废止
              </el-button>
              <el-button v-if="detail.status === 'RETIRED'" size="small" type="success" @click="onPublish(detail)">
                重新发布
              </el-button>
              <el-button size="small" type="danger" plain @click="confirmDelete(detail)">删除</el-button>
            </div>
          </div>

          <el-descriptions :column="2" border class="detail-desc">
            <el-descriptions-item label="业务主题">{{ detail.business_theme || '—' }}</el-descriptions-item>
            <el-descriptions-item label="质量状态">{{ detail.quality_status || '—' }}</el-descriptions-item>
            <el-descriptions-item label="业务目标" :span="2">{{ detail.business_goal || '—' }}</el-descriptions-item>
            <el-descriptions-item label="数据粒度" :span="2">{{ detail.grain || '—' }}</el-descriptions-item>
            <el-descriptions-item label="应用载体" :span="2">{{ detail.application_pages || '—' }}</el-descriptions-item>
            <el-descriptions-item label="对应标准模型">{{ detail.source_model_version || '—' }}</el-descriptions-item>
            <el-descriptions-item label="责任人">{{ detail.owner_name || '—' }}</el-descriptions-item>
          </el-descriptions>

          <div v-if="detail.description" class="text-block">
            <div class="block-label">数据集说明</div>
            <div>{{ detail.description }}</div>
          </div>
          <div v-if="detail.quality_evidence" class="text-block quality-block">
            <div class="block-label">质量规则与验证证据</div>
            <div>{{ detail.quality_evidence }}</div>
          </div>

          <el-tabs v-model="tab" class="detail-tabs">
            <el-tab-pane :label="`模型资产（${detail.assets.length}）`" name="assets">
              <el-table :data="detail.assets" size="small" max-height="360">
                <el-table-column label="资产编码" width="105">
                  <template #default="{ row }"><span class="mono">{{ row.asset_code || '—' }}</span></template>
                </el-table-column>
                <el-table-column prop="asset_name" label="资产名称" min-width="170" />
                <el-table-column label="来源表" min-width="220">
                  <template #default="{ row }"><span class="mono">{{ row.table_name || '—' }}</span></template>
                </el-table-column>
                <el-table-column label="归类" width="100">
                  <template #default="{ row }">{{ groupLabel(row) }}</template>
                </el-table-column>
              </el-table>
            </el-tab-pane>
            <el-tab-pane :label="`指标（${detail.indicators.length}）`" name="indicators">
              <el-table :data="detail.indicators" size="small" max-height="360">
                <el-table-column label="指标编码" width="110">
                  <template #default="{ row }"><span class="mono">{{ row.indicator_code }}</span></template>
                </el-table-column>
                <el-table-column prop="indicator_name" label="指标名称" min-width="160" />
                <el-table-column prop="theme" label="主题" width="100" />
                <el-table-column prop="unit" label="单位" width="70" />
                <el-table-column label="状态" width="86">
                  <template #default="{ row }">
                    <el-tag size="small" :type="statusType(row.status)">{{ statusLabel(row.status) }}</el-tag>
                  </template>
                </el-table-column>
              </el-table>
            </el-tab-pane>
            <el-tab-pane :label="`口径（${detail.calibers.length}）`" name="calibers">
              <el-table :data="detail.calibers" size="small" max-height="360">
                <el-table-column label="口径编码" width="180">
                  <template #default="{ row }"><span class="mono">{{ row.caliber_code }}</span></template>
                </el-table-column>
                <el-table-column prop="caliber_name" label="口径名称" min-width="160" />
                <el-table-column prop="caliber_kind" label="类别" width="100" />
                <el-table-column prop="apply_layer" label="适用层" width="90" />
                <el-table-column prop="value_type" label="取值类型" width="90" />
              </el-table>
            </el-tab-pane>
          </el-tabs>
        </template>
      </div>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { listDomains, type Domain } from '@/api/catalog'
import {
  deleteDataset,
  getDataset,
  listDatasets,
  publishDataset,
  retireDataset,
  type Dataset,
  type DatasetAsset,
  type DatasetDetail,
} from '@/api/dataset'

const router = useRouter()
const domains = ref<Domain[]>([])
const rows = ref<Dataset[]>([])
const loading = ref(false)
const drawer = ref(false)
const detailLoading = ref(false)
const detail = ref<DatasetDetail | null>(null)
const tab = ref('assets')

const filters = reactive({
  domain_code: '',
  status: '',
  keyword: '',
})

const STATUS_LABELS: Record<string, string> = {
  DRAFT: '草稿',
  PUBLISHED: '已发布',
  RETIRED: '已废止',
  OFFLINE: '已下线',
}

const publishedCount = computed(() => rows.value.filter((r) => r.status === 'PUBLISHED').length)
const draftCount = computed(() => rows.value.filter((r) => r.status === 'DRAFT').length)
const indicatorRefs = computed(() => rows.value.reduce((sum, r) => sum + (r.indicator_count || 0), 0))
const caliberRefs = computed(() => rows.value.reduce((sum, r) => sum + (r.caliber_count || 0), 0))

function statusLabel(status: string | null) {
  return STATUS_LABELS[status || ''] || status || '—'
}

function statusType(status: string | null) {
  return status === 'PUBLISHED' ? 'success' : status === 'RETIRED' || status === 'OFFLINE' ? 'info' : 'warning'
}

function domainName(code: string | null) {
  if (!code) return '跨域 / 公共'
  return domains.value.find((d) => d.domain_code === code)?.domain_name || code
}

function groupLabel(row: DatasetAsset) {
  if (row.group_type === 'PUBLIC') return '公共维度'
  if (row.group_type === 'TOPIC') return '跨域专题'
  if (row.group_type === 'DOMAIN') return domainName(row.domain_code)
  return row.group_type || '—'
}

async function reload() {
  loading.value = true
  try {
    const params: Record<string, unknown> = {}
    if (filters.domain_code) params.domain_code = filters.domain_code
    if (filters.status) params.status = filters.status
    if (filters.keyword) params.keyword = filters.keyword
    rows.value = await listDatasets(params)
  } finally {
    loading.value = false
  }
}

async function openDetail(row: Dataset) {
  drawer.value = true
  tab.value = 'assets'
  detailLoading.value = true
  try {
    detail.value = await getDataset(row.id)
  } finally {
    detailLoading.value = false
  }
}

function goCreate() {
  router.push('/datasets/new')
}

function goEdit(row: Dataset | DatasetDetail) {
  router.push(`/datasets/${row.id}/edit`)
}

async function confirmDelete(row: Dataset | DatasetDetail) {
  try {
    await ElMessageBox.confirm(
      `确定删除主题数据集「${row.dataset_name}」吗？删除后将同时移除它与模型资产、指标、口径的关联，且不可恢复。`,
      '删除确认',
      {
        type: 'warning',
        confirmButtonText: '删除',
        cancelButtonText: '取消',
        confirmButtonClass: 'el-button--danger',
      },
    )
  } catch {
    return
  }
  await deleteDataset(row.id)
  ElMessage.success('已删除')
  if (detail.value?.id === row.id) {
    drawer.value = false
    detail.value = null
  }
  await reload()
}

async function onPublish(row: Dataset | DatasetDetail) {
  try {
    const updated = await publishDataset(row.id)
    ElMessage.success('已发布')
    if (detail.value?.id === row.id) detail.value = updated
    await reload()
  } catch {
    // 错误提示由 http 拦截器统一展示
  }
}

async function onRetire(row: Dataset | DatasetDetail) {
  try {
    await ElMessageBox.confirm(`确定废止主题数据集「${row.dataset_name}」吗？`, '废止确认', {
      type: 'warning',
      confirmButtonText: '废止',
      cancelButtonText: '取消',
    })
  } catch {
    return
  }
  try {
    const updated = await retireDataset(row.id)
    ElMessage.success('已废止')
    if (detail.value?.id === row.id) detail.value = updated
    await reload()
  } catch {
    // 错误提示由 http 拦截器统一展示
  }
}

onMounted(async () => {
  domains.value = await listDomains()
  await reload()
})
</script>

<style scoped>
.summary-row {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 12px;
}
.summary-card {
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md, 12px);
  padding: 14px 16px;
  display: flex;
  align-items: baseline;
  gap: 8px;
}
.summary-label {
  color: var(--color-text-secondary);
  font-size: 13px;
  margin-right: auto;
}
.summary-card strong {
  font-size: 22px;
  color: var(--color-text);
}
.summary-hint {
  color: var(--color-text-tertiary, #8a95a8);
  font-size: 12px;
}
.table-card {
  padding: 14px 16px;
}
.filters {
  display: flex;
  gap: 10px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}
.name-cell {
  display: flex;
  align-items: center;
  gap: 8px;
}
.version {
  font-size: 11px;
  color: var(--color-text-tertiary, #8a95a8);
  border: 1px solid var(--color-border);
  border-radius: 4px;
  padding: 0 5px;
}
.ref-count {
  color: var(--color-text-secondary);
  font-size: 12px;
}
.dot {
  margin: 0 5px;
  color: var(--color-border);
}
.muted {
  color: var(--color-text-tertiary, #8a95a8);
}
.detail-body {
  padding: 0 4px 16px;
}
.detail-head {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 14px;
}
.detail-actions {
  margin-left: auto;
  display: flex;
  gap: 6px;
}
.detail-desc {
  margin-bottom: 14px;
}
.text-block {
  background: #f7f9fc;
  border: 1px solid var(--color-border);
  border-radius: 10px;
  padding: 12px 14px;
  margin-bottom: 12px;
  line-height: 1.7;
  color: var(--color-text-secondary);
}
.quality-block {
  background: #f2f8ff;
  border-color: #cfe3fb;
}
.block-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--color-text);
  margin-bottom: 4px;
}
.detail-tabs {
  margin-top: 4px;
}
@media (max-width: 1100px) {
  .summary-row {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
