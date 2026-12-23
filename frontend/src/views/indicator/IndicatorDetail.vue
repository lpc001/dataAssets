<template>
  <div v-loading="loading">
    <div class="page-header">
      <div>
        <el-button link type="primary" @click="$router.push('/indicators')">← 返回指标中心</el-button>
        <div class="page-title">{{ data?.indicator_name }}</div>
        <div class="page-sub mono">{{ data?.indicator_code }}</div>
      </div>
      <div class="page-actions">
        <el-tag :type="statusType(data?.status)">{{ statusLabel(data?.status) }}</el-tag>
        <el-button type="primary" plain @click="goEdit">编辑</el-button>
        <el-button v-if="data?.status === 'DRAFT'" type="primary" :loading="saving" @click="onPublish">发布</el-button>
        <el-button v-if="data?.status === 'PUBLISHED'" plain type="warning" @click="onRetire">废止</el-button>
      </div>
    </div>

    <el-row :gutter="16">
      <el-col :span="14">
        <div class="card panel">
          <div class="panel-title">指标信息</div>
          <el-descriptions :column="2" border>
            <el-descriptions-item label="名称">{{ data?.indicator_name || '—' }}</el-descriptions-item>
            <el-descriptions-item label="数据域">{{ domainName(data?.domain_code ?? null) }}</el-descriptions-item>
            <el-descriptions-item label="定义 / 统计口径" :span="2">
              {{ data?.indicator_def || '—' }}
            </el-descriptions-item>
            <el-descriptions-item label="计算公式" :span="2">
              <span class="mono">{{ data?.formula || '—' }}</span>
            </el-descriptions-item>
            <el-descriptions-item label="单位">{{ data?.unit || '—' }}</el-descriptions-item>
            <el-descriptions-item label="周期">{{ data?.cycle || '—' }}</el-descriptions-item>
            <el-descriptions-item label="责任人">{{ data?.owner_name || '—' }}</el-descriptions-item>
            <el-descriptions-item label="状态">{{ statusLabel(data?.status) }}</el-descriptions-item>
          </el-descriptions>
          <el-alert
            v-if="formulaMismatch"
            type="warning"
            :closable="false"
            show-icon
            :title="`已保存的公式与当前来源字段不一致；按当前配置应为 ${expectedFormula}`"
            style="margin-top: 12px"
          />
        </div>

        <div class="card panel">
          <div class="panel-title">取数路径</div>
          <div v-if="data?.source_path" class="path">
            <div class="path-row"><span class="label">来源资产</span>{{ data.source_path.asset_name }}</div>
            <div class="path-row">
              <span class="label">取数字段</span>
              <span class="mono">{{ data.source_path.schema_name }}.{{ data.source_path.table_name }}.{{ data.source_path.column_name }}</span>
              <span class="type">{{ data.source_path.data_type }}</span>
            </div>
            <div class="path-row"><span class="label">聚合方式</span>{{ aggLabel(data.aggregation) }}</div>
            <div class="path-row" v-if="data.calc_type === 'RATIO'">
              <span class="label">分母字段</span>
              <template v-if="data.denominator_path">
                <span class="mono">
                  {{ data.denominator_path.schema_name }}.{{ data.denominator_path.table_name }}.{{ data.denominator_path.column_name }}
                </span>
                <span class="type">{{ aggLabel(data.denominator_aggregation || undefined) }}</span>
              </template>
              <span v-else class="type">未设置分母字段</span>
            </div>
            <div class="path-row">
              <span class="label">统计维度</span>
              <template v-if="data.dimensions.length">
                <el-tag v-for="dim in data.dimensions" :key="dim.id" size="small" style="margin-right: 6px">
                  {{ dim.column_name }}{{ dim.dimension_type === 'TIME' ? '（' + grainLabel(dim.time_grain) + '）' : '' }}
                </el-tag>
              </template>
              <span v-else class="type">未设置维度（总计）</span>
            </div>
            <div class="path-row" v-if="data.joins.length">
              <span class="label">关联资产</span>
              <el-tag v-for="j in data.joins" :key="j.id" size="small" style="margin-right: 6px">
                {{ j.asset_name }}（{{ j.left_column_name }} = {{ j.right_column_name }}）
              </el-tag>
            </div>
            <div class="path-row"><span class="label">数据来源</span>由该资产所属数据源提供（只读）</div>
          </div>
          <el-alert v-else type="error" :closable="false" show-icon title="来源字段未挂载，无法发布" />
        </div>

        <div class="card panel">
          <div class="panel-title">数据预览</div>
          <div class="preview-toolbar">
            <el-button type="primary" :loading="previewLoading" :disabled="!data?.source_path" @click="onPreview">
              预览数据
            </el-button>
            <span class="hint">按指标已配置的统计维度、关联资产和聚合方式汇总，最多返回 20 行。</span>
          </div>
          <template v-if="preview">
            <div class="hint preview-hint">{{ preview.hint }}</div>
            <el-table :data="previewRows" size="small" max-height="320">
              <el-table-column
                v-for="col in preview.columns"
                :key="col"
                :prop="col"
                :label="col"
                min-width="120"
              />
            </el-table>
            <div v-if="!previewRows.length" class="empty">暂无数据</div>
          </template>
          <div v-else class="empty">点击“预览数据”查看按当前指标配置汇总的结果。</div>
        </div>
      </el-col>

      <el-col :span="10">
        <div class="card panel">
          <div class="panel-title">校验结果</div>
          <el-table :data="data?.issues ?? []" size="small" max-height="300">
            <el-table-column label="级别" width="80">
              <template #default="{ row }">
                <el-tag size="small" :type="row.severity === 'BLOCK' ? 'danger' : 'warning'">
                  {{ row.severity === 'BLOCK' ? '阻断' : '警告' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="rule_name" label="规则" width="110" />
            <el-table-column prop="message" label="说明" min-width="170" show-overflow-tooltip />
          </el-table>
          <el-empty v-if="data && !data.issues.length" description="校验通过" :image-size="60" />
        </div>

        <div class="card panel">
          <div class="panel-title">版本历史</div>
          <div v-for="v in data?.versions ?? []" :key="v.version_no" class="version">
            v{{ v.version_no }} · {{ v.comment }} · {{ v.changed_by }} · {{ fmt(v.changed_at) }}
          </div>
          <div v-if="!data?.versions?.length" class="empty">暂无变更</div>
        </div>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { listDomains, type Domain } from '@/api/catalog'
import {
  getIndicator,
  previewAggregate,
  publishIndicator,
  retireIndicator,
  type AggregatePreview,
  type IndicatorDetail,
} from '@/api/indicator'

const route = useRoute()
const router = useRouter()
const loading = ref(false)
const saving = ref(false)
const previewLoading = ref(false)
const data = ref<IndicatorDetail | null>(null)
const domains = ref<Domain[]>([])
const preview = ref<AggregatePreview | null>(null)
const previewRows = ref<Record<string, unknown>[]>([])
function aggCall(agg: string, column: string) {
  return agg === 'COUNT_DISTINCT' ? `COUNT(DISTINCT ${column})` : `${agg}(${column})`
}

function aggExpr(agg: string, column: string, filter: string | null) {
  const base = aggCall(agg, column)
  return filter && filter.trim() ? `${base} WHERE ${filter.trim()}` : base
}

const expectedFormula = computed(() => {
  const detail = data.value
  if (!detail?.source_path?.column_name || !detail.aggregation) return ''
  const numerator = aggExpr(detail.aggregation, detail.source_path.column_name, detail.source_filter)
  if (detail.calc_type === 'SHARE') return `${numerator} / TOTAL`
  if (detail.calc_type === 'RATIO') {
    const denominator = detail.denominator_path?.column_name
    if (!denominator || !detail.denominator_aggregation) return ''
    let text = `${numerator}/${aggExpr(detail.denominator_aggregation, denominator, detail.denominator_filter)}`
    if (detail.ratio_divisor && Number(detail.ratio_divisor) !== 1) text += `/${detail.ratio_divisor}`
    return text
  }
  return numerator
})
const formulaMismatch = computed(
  () => !!data.value?.formula && !!expectedFormula.value && data.value.formula !== expectedFormula.value,
)

const STATUS_LABELS: Record<string, string> = { DRAFT: '草稿', PUBLISHED: '已发布', RETIRED: '已废止' }
const AGG_LABELS: Record<string, string> = {
  SUM: '求和',
  AVG: '平均',
  COUNT: '计数',
  COUNT_DISTINCT: '去重计数',
  MAX: '最大',
  MIN: '最小',
}
const GRAIN_LABELS: Record<string, string> = { YEAR: '年', QUARTER: '季', MONTH: '月', DAY: '日' }

function aggLabel(value?: string) {
  return value ? AGG_LABELS[value] || value : '—'
}

function grainLabel(value: string | null) {
  return value ? GRAIN_LABELS[value] || value : '未指定'
}

function statusLabel(status?: string) {
  return status ? STATUS_LABELS[status] || status : ''
}

function statusType(status?: string) {
  return status === 'PUBLISHED' ? 'success' : status === 'RETIRED' ? 'info' : 'warning'
}

function domainName(code: string | null) {
  if (!code) return '公共'
  return domains.value.find((d) => d.domain_code === code)?.domain_name || code
}

function fmt(value: string | null) {
  return value ? value.replace('T', ' ').slice(0, 16) : '—'
}

function goEdit() {
  router.push(`/indicators/${route.params.id}/edit`)
}

async function load() {
  loading.value = true
  try {
    const detail = await getIndicator(Number(route.params.id))
    data.value = detail
    preview.value = null
    previewRows.value = []
  } finally {
    loading.value = false
  }
}

async function onPreview() {
  if (!data.value?.source_path?.asset_column_id) {
    ElMessage.warning('来源字段未挂载，无法预览')
    return
  }
  const detail = data.value
  const source = detail.source_path
  if (!source) return
  previewLoading.value = true
  try {
    const result = await previewAggregate({
      asset_id: source.asset_id,
      measure_asset_column_id: source.asset_column_id,
      aggregation: detail.aggregation,
      calc_type: detail.calc_type,
      source_filter: detail.source_filter,
      denominator_asset_column_id: detail.calc_type === 'RATIO' ? detail.denominator_asset_column_id : null,
      denominator_aggregation: detail.calc_type === 'RATIO' ? detail.denominator_aggregation : null,
      denominator_filter: detail.calc_type === 'RATIO' ? detail.denominator_filter : null,
      ratio_divisor: detail.calc_type === 'RATIO' ? detail.ratio_divisor : 1,
      dimensions: detail.dimensions.map((d) => ({
        asset_column_id: d.asset_column_id,
        time_grain: d.time_grain,
      })),
      joins: detail.joins.map((j) => ({
        asset_id: j.asset_id,
        left_asset_column_id: j.left_asset_column_id,
        right_asset_column_id: j.right_asset_column_id,
        join_type: j.join_type,
      })),
    })
    preview.value = result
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

async function onPublish() {
  try {
    await publishIndicator(Number(route.params.id))
    ElMessage.success('已发布')
    await load()
  } catch (e: any) {
    const detail = e?.response?.data?.detail
    if (detail?.issues) {
      ElMessage.error(`存在 ${detail.issues.filter((i: any) => i.severity === 'BLOCK').length} 个阻断问题，不能发布`)
    } else {
      ElMessage.error(typeof detail === 'string' ? detail : '发布失败')
    }
  }
}

async function onRetire() {
  await ElMessageBox.confirm('废止后指标保留历史但不可再引用，确认？', '废止确认', { type: 'warning' })
  await retireIndicator(Number(route.params.id))
  ElMessage.success('已废止')
  await load()
}

onMounted(async () => {
  domains.value = await listDomains()
  await load()
})
</script>

<style scoped>
.panel {
  padding: 16px 18px;
  margin-bottom: 16px;
}
.panel-title {
  font-size: 14px;
  font-weight: 600;
  margin-bottom: 12px;
}
.path-row {
  font-size: 13px;
  margin-bottom: 8px;
}
.label {
  display: inline-block;
  width: 84px;
  color: var(--color-text-secondary);
}
.type {
  margin-left: 8px;
  font-size: 12px;
  color: var(--color-text-secondary);
}
.version {
  font-size: 12.5px;
  color: var(--color-text-secondary);
  padding: 6px 0;
  border-bottom: 1px dashed var(--color-border);
}
.empty {
  font-size: 12.5px;
  color: var(--color-text-secondary);
}
.hint {
  margin-left: 12px;
  font-size: 12px;
  color: var(--color-text-secondary);
}
.preview-toolbar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  margin-bottom: 10px;
}
.preview-hint {
  margin: 0 0 8px;
}
</style>
