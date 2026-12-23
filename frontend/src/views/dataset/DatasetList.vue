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
            <el-tag v-if="detail.latest_version_no" size="small" type="info" effect="plain">
              最近快照 #{{ detail.latest_version_no }}
            </el-tag>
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
            <el-tab-pane :label="`指标与口径（${detail.indicators.length}/${detail.calibers.length}）`" name="indicators">
              <div class="relation-summary">
                <span>指标 <b>{{ detail.indicators.length }}</b></span>
                <span class="ok">已关联口径 <b>{{ linkedIndicatorCount }}</b></span>
                <span v-if="unlinkedIndicators.length" class="warn">
                  未关联口径 <b>{{ unlinkedIndicators.length }}</b>
                </span>
                <span v-if="unincludedIndicators.length" class="warn">
                  口径未纳入 <b>{{ unincludedIndicators.length }}</b>
                </span>
                <span>口径 <b>{{ detail.calibers.length }}</b></span>
                <span class="ok">被指标引用 <b>{{ usedCaliberCount }}</b></span>
                <span v-if="unusedCalibers.length" class="warn">
                  未被引用 <b>{{ unusedCalibers.length }}</b>
                </span>
              </div>

              <div class="section-label">指标 → 关联口径</div>
              <el-table :data="detail.indicators" size="small" max-height="260">
                <el-table-column label="指标编码" width="105">
                  <template #default="{ row }"><span class="mono">{{ row.indicator_code }}</span></template>
                </el-table-column>
                <el-table-column prop="indicator_name" label="指标名称" min-width="145" />
                <el-table-column label="关联口径" min-width="195">
                  <template #default="{ row }">
                    <template v-if="row.caliber_id && caliberById.get(row.caliber_id)">
                      <el-tag size="small" effect="plain">{{ caliberById.get(row.caliber_id)?.caliber_name }}</el-tag>
                      <span class="caliber-code">{{ caliberById.get(row.caliber_id)?.caliber_code }}</span>
                    </template>
                    <el-tag v-else-if="row.caliber_id" size="small" type="warning" effect="plain">
                      口径未纳入数据集
                    </el-tag>
                    <el-tag v-else size="small" type="info" effect="plain">未关联口径</el-tag>
                  </template>
                </el-table-column>
                <el-table-column label="状态" width="80">
                  <template #default="{ row }">
                    <el-tag size="small" :type="statusType(row.status)">{{ statusLabel(row.status) }}</el-tag>
                  </template>
                </el-table-column>
              </el-table>

              <div class="section-label">口径 → 引用指标</div>
              <el-table :data="detail.calibers" size="small" max-height="240" empty-text="暂无口径">
                <el-table-column label="口径编码" width="165">
                  <template #default="{ row }"><span class="mono">{{ row.caliber_code }}</span></template>
                </el-table-column>
                <el-table-column prop="caliber_name" label="口径名称" min-width="145" />
                <el-table-column label="类别" width="85">
                  <template #default="{ row }">{{ caliberKindLabel(row.caliber_kind) }}</template>
                </el-table-column>
                <el-table-column label="引用指标" min-width="220">
                  <template #default="{ row }">
                    <div v-if="indicatorsForCaliber(row.caliber_id).length" class="use-tags">
                      <el-tag
                        v-for="item in indicatorsForCaliber(row.caliber_id)"
                        :key="item.indicator_id"
                        size="small"
                        type="info"
                        effect="plain"
                      >
                        {{ item.indicator_code }} {{ item.indicator_name }}
                      </el-tag>
                    </div>
                    <span v-else class="muted">未被数据集内指标引用</span>
                  </template>
                </el-table-column>
              </el-table>

              <div v-if="unlinkedIndicators.length || unusedCalibers.length" class="relation-note">
                <div v-if="unlinkedIndicators.length">
                  未关联口径的指标：{{ unlinkedIndicators.map((i) => i.indicator_code).join('、') }}
                </div>
                <div v-if="unusedCalibers.length">
                  未被指标引用的口径：{{ unusedCalibers.map((c) => c.caliber_code).join('、') }}
                </div>
              </div>
            </el-tab-pane>
            <el-tab-pane label="数据预览" name="preview">
              <div v-loading="previewFieldsLoading" class="preview-pane">
                <div v-if="!detail.indicators.length" class="muted">数据集尚未关联指标，无法预览。</div>
                <template v-else>
                  <div class="preview-toolbar">
                    <el-select
                      v-model="previewIndicatorId"
                      filterable
                      placeholder="选择数据集内指标"
                      style="width: 300px"
                      @change="onPreviewIndicatorChange"
                    >
                      <el-option
                        v-for="i in detail.indicators"
                        :key="i.indicator_id"
                        :label="`${i.indicator_name}（${i.indicator_code}）`"
                        :value="i.indicator_id"
                      />
                    </el-select>
                    <span v-if="previewMeta" class="preview-meta">
                      {{ previewMeta.source_table }}.{{ previewMeta.source_column }} · {{ previewMeta.aggregation }}
                    </span>
                    <el-button
                      type="primary"
                      :loading="previewLoading"
                      :disabled="!previewIndicatorId"
                      @click="runPreview"
                    >
                      预览数据
                    </el-button>
                  </div>
                  <div v-if="!previewMeta && !previewFieldsLoading && previewIndicatorId" class="preview-hint">
                    点击“预览数据”时将自动加载字段。
                  </div>
                  <div v-if="previewMeta" class="preview-controls">
                    <el-select
                      v-model="previewCategoryIds"
                      multiple
                      collapse-tags
                      collapse-tags-tooltip
                      filterable
                      clearable
                      placeholder="分类维度（可选）"
                      style="width: 320px"
                    >
                      <el-option
                        v-for="f in previewCategoryFields"
                        :key="f.id"
                        :label="fieldLabel(f)"
                        :value="f.id"
                      />
                    </el-select>
                    <el-select
                      v-model="previewTimeColumnId"
                      clearable
                      placeholder="时间维度（可选）"
                      style="width: 240px"
                    >
                      <el-option
                        v-for="f in previewTimeFields"
                        :key="f.id"
                        :label="fieldLabel(f)"
                        :value="f.id"
                      />
                    </el-select>
                    <el-select v-if="previewTimeColumnId" v-model="previewTimeGrain" style="width: 110px">
                      <el-option label="按年" value="YEAR" />
                      <el-option label="按季" value="QUARTER" />
                      <el-option label="按月" value="MONTH" />
                      <el-option label="按日" value="DAY" />
                    </el-select>
                    <span class="preview-hint">按指标来源表字段分组</span>
                  </div>
                  <div v-if="previewResult" class="preview-result">
                    <div class="preview-hint">{{ previewResult.hint }} · 最多 20 行</div>
                    <el-table :data="previewRows" size="small" max-height="320">
                      <el-table-column
                        v-for="col in previewResult.columns"
                        :key="col"
                        :prop="col"
                        :label="col"
                        min-width="120"
                      />
                    </el-table>
                    <div v-if="!previewRows.length" class="preview-empty">暂无数据</div>
                  </div>
                </template>
              </div>
            </el-tab-pane>
            <el-tab-pane :label="`版本记录（${detail.versions.length}）`" name="versions">
              <el-table :data="detail.versions" size="small" max-height="360" empty-text="暂无发布版本">
                <el-table-column label="版本号" width="80">
                  <template #default="{ row }">#{{ row.version_no }}</template>
                </el-table-column>
                <el-table-column prop="version_label" label="版本标识" width="90" />
                <el-table-column label="发布时间" width="165">
                  <template #default="{ row }">{{ fmtTime(row.created_at) }}</template>
                </el-table-column>
                <el-table-column prop="created_by" label="发布人" width="110" />
                <el-table-column label="快照哈希" min-width="175">
                  <template #default="{ row }">
                    <span class="mono">{{ row.snapshot_hash.slice(0, 16) }}…</span>
                  </template>
                </el-table-column>
                <el-table-column prop="comment" label="说明" min-width="140" />
              </el-table>
            </el-tab-pane>
          </el-tabs>
        </template>
      </div>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { listDomains, type Domain } from '@/api/catalog'
import {
  deleteDataset,
  getDataset,
  getDatasetPreviewFields,
  getDatasetPublishCheck,
  listDatasets,
  previewDataset,
  publishDataset,
  retireDataset,
  type Dataset,
  type DatasetAsset,
  type DatasetDetail,
  type DatasetPreview,
  type DatasetPreviewDimension,
  type DatasetPreviewField,
  type DatasetPreviewFields,
} from '@/api/dataset'

const router = useRouter()
const domains = ref<Domain[]>([])
const rows = ref<Dataset[]>([])
const loading = ref(false)
const drawer = ref(false)
const detailLoading = ref(false)
const detail = ref<DatasetDetail | null>(null)
const tab = ref('assets')

const previewIndicatorId = ref<number | null>(null)
const previewMeta = ref<DatasetPreviewFields | null>(null)
const previewResult = ref<DatasetPreview | null>(null)
const previewRows = ref<Record<string, unknown>[]>([])
const previewCategoryIds = ref<number[]>([])
const previewTimeColumnId = ref<number | null>(null)
const previewTimeGrain = ref('MONTH')
const previewFieldsLoading = ref(false)
const previewLoading = ref(false)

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
const previewCategoryFields = computed(() =>
  (previewMeta.value?.fields ?? []).filter((f) => f.dimension_type !== 'TIME'),
)
const previewTimeFields = computed(() =>
  (previewMeta.value?.fields ?? []).filter((f) => f.dimension_type === 'TIME'),
)
const caliberById = computed(
  () => new Map((detail.value?.calibers ?? []).map((caliber) => [caliber.caliber_id, caliber])),
)
const linkedIndicatorCount = computed(
  () =>
    (detail.value?.indicators ?? []).filter(
      (indicator) => indicator.caliber_id && caliberById.value.has(indicator.caliber_id),
    ).length,
)
const unlinkedIndicators = computed(
  () => (detail.value?.indicators ?? []).filter((indicator) => !indicator.caliber_id),
)
const unincludedIndicators = computed(
  () =>
    (detail.value?.indicators ?? []).filter(
      (indicator) => indicator.caliber_id && !caliberById.value.has(indicator.caliber_id),
    ),
)
const usedCaliberCount = computed(
  () =>
    (detail.value?.calibers ?? []).filter((caliber) =>
      (detail.value?.indicators ?? []).some((indicator) => indicator.caliber_id === caliber.caliber_id),
    ).length,
)
const unusedCalibers = computed(
  () =>
    (detail.value?.calibers ?? []).filter(
      (caliber) =>
        !(detail.value?.indicators ?? []).some((indicator) => indicator.caliber_id === caliber.caliber_id),
    ),
)

function indicatorsForCaliber(caliberId: number) {
  return (detail.value?.indicators ?? []).filter((indicator) => indicator.caliber_id === caliberId)
}

function caliberKindLabel(kind: string | null) {
  if (kind === 'ENUM') return '枚举'
  if (kind === 'SLA') return '时限/SLA'
  if (kind === 'INDICATOR') return '指标'
  return kind || '—'
}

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

function resetPreview() {
  previewIndicatorId.value = null
  previewMeta.value = null
  previewResult.value = null
  previewRows.value = []
  previewCategoryIds.value = []
  previewTimeColumnId.value = null
  previewTimeGrain.value = 'MONTH'
}

function fieldLabel(field: DatasetPreviewField) {
  return field.business_name ? `${field.business_name}（${field.column_name}）` : field.column_name
}

function fmtTime(value: string | null | undefined) {
  return value ? value.replace('T', ' ').slice(0, 19) : '—'
}

async function openDetail(row: Dataset) {
  drawer.value = true
  tab.value = 'assets'
  resetPreview()
  detailLoading.value = true
  try {
    detail.value = await getDataset(row.id)
  } finally {
    detailLoading.value = false
  }
}

async function ensurePreviewLoaded() {
  if (!detail.value || !detail.value.indicators.length) return
  if (!previewIndicatorId.value) {
    previewIndicatorId.value = detail.value.indicators[0].indicator_id
  }
  if (!previewMeta.value) {
    await loadPreviewFields(previewIndicatorId.value)
  }
}

watch(tab, (value) => {
  if (value === 'preview') {
    void ensurePreviewLoaded()
  }
})

async function loadPreviewFields(indicatorId: number) {
  if (!detail.value) return
  previewFieldsLoading.value = true
  previewMeta.value = null
  previewResult.value = null
  previewRows.value = []
  previewCategoryIds.value = []
  previewTimeColumnId.value = null
  try {
    const meta = await getDatasetPreviewFields(detail.value.id, indicatorId)
    previewMeta.value = meta
    const timeFields = meta.fields.filter((f) => f.dimension_type === 'TIME')
    if (timeFields.length) {
      const preferred = timeFields.find((f) => f.column_name === 'ds') || timeFields[0]
      previewTimeColumnId.value = preferred.id
      previewTimeGrain.value = 'MONTH'
    }
  } catch {
    // 错误提示由 http 拦截器统一展示；保持字段为空，用户可重试
  } finally {
    previewFieldsLoading.value = false
  }
}

async function onPreviewIndicatorChange(indicatorId: number) {
  previewIndicatorId.value = indicatorId
  await loadPreviewFields(indicatorId)
}

async function runPreview() {
  if (!detail.value || !previewIndicatorId.value) return
  previewLoading.value = true
  try {
    if (!previewMeta.value) {
      await loadPreviewFields(previewIndicatorId.value)
    }
    if (!previewMeta.value) return
    const dimensions: DatasetPreviewDimension[] = previewCategoryIds.value.map((id) => ({ asset_column_id: id }))
    if (previewTimeColumnId.value) {
      dimensions.push({ asset_column_id: previewTimeColumnId.value, time_grain: previewTimeGrain.value })
    }
    const result = await previewDataset(detail.value.id, {
      indicator_id: previewIndicatorId.value,
      dimensions,
      limit: 20,
    })
    previewResult.value = result
    const rows: Record<string, unknown>[] = []
    for (const row of result.rows) {
      const obj: Record<string, unknown> = {}
      result.columns.forEach((col, index) => {
        obj[col] = row[index]
      })
      rows.push(obj)
    }
    previewRows.value = rows
  } catch {
    // 错误提示由 http 拦截器统一展示
  } finally {
    previewLoading.value = false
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
  let check
  try {
    check = await getDatasetPublishCheck(row.id)
  } catch {
    return
  }
  if (!check.can_publish) {
    const blocks = check.issues.filter((i) => i.severity === 'BLOCK').map((i) => i.message)
    ElMessage.error(`发布校验未通过：${blocks.join('；')}`)
    return
  }
  const warnings = check.issues.filter((i) => i.severity === 'WARN').map((i) => i.message)
  const warningText = warnings.length ? `\n\n以下警告不影响发布，请确认：\n${warnings.join('；')}` : ''
  try {
    await ElMessageBox.confirm(
      `将发布「${row.dataset_name}」并生成版本快照。${warningText}`,
      '发布确认',
      { type: warnings.length ? 'warning' : 'info', confirmButtonText: '确认发布', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  try {
    const updated = await publishDataset(row.id)
    ElMessage.success(`已发布（版本 #${updated.latest_version_no ?? ''}）`)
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
.relation-summary {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px 14px;
  margin-bottom: 12px;
  padding: 9px 12px;
  background: #f7f9fc;
  border: 1px solid var(--color-border);
  border-radius: 8px;
  color: var(--color-text-secondary);
  font-size: 12px;
}
.relation-summary b {
  color: var(--color-text);
  font-family: var(--num);
  font-size: 14px;
}
.relation-summary .ok b {
  color: #18a058;
}
.relation-summary .warn b {
  color: #e6a23c;
}
.section-label {
  margin: 12px 0 6px;
  color: var(--color-text);
  font-size: 13px;
  font-weight: 600;
}
.caliber-code {
  margin-left: 6px;
  color: var(--color-text-tertiary, #8a95a8);
  font-size: 11px;
  font-family: Consolas, 'Courier New', monospace;
}
.use-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}
.relation-note {
  margin-top: 10px;
  padding: 8px 10px;
  background: #fff8eb;
  border: 1px solid #f3d19e;
  border-radius: 6px;
  color: #a86b1f;
  font-size: 12px;
  line-height: 1.7;
}
.preview-pane {
  min-height: 260px;
}
.preview-toolbar,
.preview-controls {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}
.preview-toolbar {
  margin-bottom: 10px;
}
.preview-controls {
  margin-bottom: 12px;
}
.preview-meta {
  color: var(--color-text-secondary);
  font-size: 12px;
  font-family: Consolas, 'Courier New', monospace;
}
.preview-hint {
  color: var(--color-text-tertiary, #8a95a8);
  font-size: 12px;
}
.preview-result {
  margin-top: 12px;
}
.preview-empty {
  text-align: center;
  color: var(--color-text-tertiary, #8a95a8);
  padding: 18px 0;
}
@media (max-width: 1100px) {
  .summary-row {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
