<template>
  <div v-loading="loading">
    <div class="page-header">
      <div>
        <el-button link type="primary" @click="goBack">← 返回主题数据集</el-button>
        <div class="page-title">{{ isEdit ? '编辑主题数据集' : '新建主题数据集' }}</div>
        <div class="page-sub">
          维护数据集基本信息、模型资产、指标与口径；草稿保存后可再发布，发布时会生成版本快照。
        </div>
      </div>
      <div class="page-actions">
        <el-button @click="goBack">取消</el-button>
        <el-button type="primary" :loading="saving" @click="onSave">保存</el-button>
      </div>
    </div>

    <el-alert
      v-if="isEdit && currentStatus === 'PUBLISHED'"
      class="publish-note"
      type="warning"
      :closable="false"
      show-icon
      title="当前数据集已发布；保存修改后会回到草稿状态，需要重新发布生成新版本快照，原发布版本仍会保留。"
    />
    <el-form ref="formRef" :model="form" :rules="rules" label-position="top">
      <el-tabs v-model="tab" class="form-tabs">
        <el-tab-pane label="基本信息" name="basic">
          <div class="form-card">
            <div class="form-grid">
              <el-form-item label="数据集编码" prop="dataset_code">
                <el-input v-model="form.dataset_code" clearable placeholder="留空将按数据域自动生成，如 DS-MKT-001" />
                <div class="field-tip">留空时由系统自动生成；创建后也可修改。</div>
              </el-form-item>
              <el-form-item label="数据集名称" prop="dataset_name">
                <el-input v-model="form.dataset_name" maxlength="128" placeholder="如：营销计收回款主题数据集" />
              </el-form-item>

              <el-form-item label="数据域">
                <el-select v-model="form.domain_code" clearable placeholder="选择数据域（跨域数据集可不选）" style="width: 100%">
                  <el-option v-for="d in domains" :key="d.domain_code" :label="d.domain_name" :value="d.domain_code" />
                </el-select>
              </el-form-item>
              <el-form-item label="业务主题">
                <el-input v-model="form.business_theme" placeholder="如：营销计收回款" />
              </el-form-item>

              <el-form-item label="版本">
                <el-input v-model="form.version" placeholder="V0.1" />
              </el-form-item>
              <el-form-item label="质量状态">
                <el-select
                  v-model="form.quality_status"
                  filterable
                  allow-create
                  clearable
                  default-first-option
                  placeholder="选择或输入质量状态"
                  style="width: 100%"
                >
                  <el-option label="未评估" value="未评估" />
                  <el-option label="Mock验证通过" value="Mock验证通过" />
                  <el-option label="已验证" value="已验证" />
                  <el-option label="待复核" value="待复核" />
                </el-select>
              </el-form-item>

              <el-form-item label="责任人">
                <el-input v-model="form.owner_name" placeholder="如：水务加" />
              </el-form-item>
              <el-form-item label="对应标准模型">
                <el-input v-model="form.source_model_version" placeholder="如：标准模型基线 V0.1" />
              </el-form-item>

              <el-form-item label="数据粒度" class="span-2">
                <el-input v-model="form.grain" placeholder="如：明细：账单/缴费/欠费；汇总：水司/月、客户/月" />
              </el-form-item>
              <el-form-item label="业务目标" class="span-2">
                <el-input v-model="form.business_goal" type="textarea" :rows="3" placeholder="说明这个数据集支撑哪些管理目标和业务决策" />
              </el-form-item>
              <el-form-item label="应用载体" class="span-2">
                <el-input v-model="form.application_pages" type="textarea" :rows="2" placeholder="如：驾驶舱营销管理页、客户服务页" />
              </el-form-item>
              <el-form-item label="数据集说明" class="span-2">
                <el-input v-model="form.description" type="textarea" :rows="3" placeholder="数据集范围、来源、适用边界等" />
              </el-form-item>
              <el-form-item label="质量规则与验证证据" class="span-2">
                <el-input v-model="form.quality_evidence" type="textarea" :rows="3" placeholder="记录自动化检查、Mock 验证、指标复算和已知问题" />
              </el-form-item>
            </div>
          </div>
        </el-tab-pane>

        <el-tab-pane :label="`模型资产（${form.asset_ids.length}）`" name="assets">
          <div class="form-card">
            <div class="picker-actions">
              <el-button size="small" @click="addSharedAssets">加入共享维度</el-button>
              <el-button size="small" :disabled="!form.domain_code" @click="addDomainAssets">加入本域资产</el-button>
              <span class="tip">共享维度可跨域复用；本域资产归属：{{ form.domain_code ? domainName(form.domain_code) : '未选择数据域' }}。</span>
            </div>
            <MultiPicker
              v-model="form.asset_ids"
              :items="assetItems"
              search-placeholder="搜索资产名称 / 编码 / 来源表"
              empty-text="没有可选资产"
            />
          </div>
        </el-tab-pane>

        <el-tab-pane :label="`指标（${form.indicator_ids.length}）`" name="indicators">
          <div class="form-card">
            <div class="picker-actions">
              <el-button size="small" :disabled="!form.domain_code" @click="addDomainBaselineIndicators">
                加入本域基线指标
              </el-button>
              <span class="tip">仅加入标准模型基线导入的指标；演示/自建指标可按需在下方手动勾选。</span>
            </div>
            <MultiPicker
              v-model="form.indicator_ids"
              :items="indicatorItems"
              search-placeholder="搜索指标编码 / 名称 / 主题"
              empty-text="没有可选指标"
            />
          </div>
        </el-tab-pane>

        <el-tab-pane :label="`口径（${form.caliber_ids.length}）`" name="calibers">
          <div class="form-card">
            <div class="picker-actions">
              <el-button size="small" :disabled="!form.indicator_ids.length" @click="addCalibersFromIndicators">
                补入已选指标口径
              </el-button>
              <el-button size="small" @click="addAllCalibers">加入全部口径</el-button>
              <span class="tip">按指标关联口径自动带入，避免手工重复查找；不适用口径可自行取消勾选。</span>
            </div>
            <MultiPicker
              v-model="form.caliber_ids"
              :items="caliberItems"
              search-placeholder="搜索口径编码 / 名称 / 类别"
              empty-text="没有可选口径"
            />
          </div>
        </el-tab-pane>
      </el-tabs>
    </el-form>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import type { FormInstance, FormRules } from 'element-plus'
import { listDomains, type Domain } from '@/api/catalog'
import {
  createDataset,
  getDataset,
  getDatasetFormOptions,
  updateDataset,
  type DatasetFormOptions,
  type DatasetPayload,
  type DatasetOptionAsset,
  type DatasetOptionIndicator,
  type DatasetOptionCaliber,
} from '@/api/dataset'
import MultiPicker from '@/components/MultiPicker.vue'

interface DatasetFormState {
  dataset_code: string
  dataset_name: string
  domain_code: string
  business_theme: string
  business_goal: string
  description: string
  grain: string
  version: string
  quality_status: string
  quality_evidence: string
  source_model_version: string
  application_pages: string
  owner_name: string
  asset_ids: number[]
  indicator_ids: number[]
  caliber_ids: number[]
}

const route = useRoute()
const router = useRouter()
const datasetId = computed(() => (route.params.id ? Number(route.params.id) : null))
const isEdit = computed(() => datasetId.value !== null)

const loading = ref(false)
const saving = ref(false)
const currentStatus = ref('DRAFT')
const tab = ref('basic')
const formRef = ref<FormInstance>()
const domains = ref<Domain[]>([])
const options = ref<DatasetFormOptions>({ assets: [], indicators: [], calibers: [] })

const form = reactive<DatasetFormState>({
  dataset_code: '',
  dataset_name: '',
  domain_code: '',
  business_theme: '',
  business_goal: '',
  description: '',
  grain: '',
  version: 'V0.1',
  quality_status: '',
  quality_evidence: '',
  source_model_version: '标准模型基线 V0.1',
  application_pages: '',
  owner_name: '水务加',
  asset_ids: [],
  indicator_ids: [],
  caliber_ids: [],
})

const rules: FormRules = {
  dataset_name: [{ required: true, message: '请输入数据集名称', trigger: 'blur' }],
}

function domainName(code: string | null | undefined) {
  if (!code) return '跨域 / 公共'
  return domains.value.find((d) => d.domain_code === code)?.domain_name || code
}

function caliberKindLabel(kind: string | null | undefined) {
  if (kind === 'ENUM') return '枚举口径'
  if (kind === 'SLA') return '时限 / SLA 口径'
  if (kind === 'INDICATOR') return '指标口径'
  return '其他口径'
}

const assetItems = computed(() =>
  options.value.assets.map((asset: DatasetOptionAsset) => ({
    id: asset.id,
    label: asset.asset_name,
    sublabel: [asset.asset_code, asset.table_name].filter(Boolean).join(' · '),
    groupLabel:
      asset.group_type === 'PUBLIC'
        ? '共享维度'
        : asset.group_type === 'TOPIC'
          ? '跨域专题'
          : asset.group_type === 'DOMAIN'
            ? domainName(asset.domain_code)
            : '未归类',
  })),
)

const indicatorItems = computed(() =>
  options.value.indicators.map((indicator: DatasetOptionIndicator) => {
    const group = indicator.theme || domainName(indicator.domain_code)
    return {
      id: indicator.id,
      label: indicator.indicator_name,
      sublabel: [
        indicator.indicator_code,
        indicator.unit,
        indicator.caliber_name ? `口径：${indicator.caliber_name}` : '未关联口径',
      ]
        .filter(Boolean)
        .join(' · '),
      groupLabel: indicator.source_type === 'IMPORT' ? group : `${group}（演示/自建）`,
    }
  }),
)

const caliberItems = computed(() =>
  options.value.calibers.map((caliber: DatasetOptionCaliber) => ({
    id: caliber.id,
    label: caliber.caliber_name,
    sublabel: [caliber.caliber_code, caliber.apply_layer].filter(Boolean).join(' · '),
    groupLabel: caliberKindLabel(caliber.caliber_kind),
  })),
)

function addIds(current: number[], ids: number[]) {
  const set = new Set(current)
  for (const id of ids) set.add(id)
  return [...set]
}

function addSharedAssets() {
  form.asset_ids = addIds(
    form.asset_ids,
    options.value.assets.filter((asset) => asset.group_type === 'PUBLIC').map((asset) => asset.id),
  )
}

function addDomainAssets() {
  if (!form.domain_code) return
  form.asset_ids = addIds(
    form.asset_ids,
    options.value.assets
      .filter((asset) => asset.group_type === 'DOMAIN' && asset.domain_code === form.domain_code)
      .map((asset) => asset.id),
  )
}

function addDomainBaselineIndicators() {
  if (!form.domain_code) return
  form.indicator_ids = addIds(
    form.indicator_ids,
    options.value.indicators
      .filter((indicator) => indicator.source_type === 'IMPORT' && indicator.domain_code === form.domain_code)
      .map((indicator) => indicator.id),
  )
}

function addCalibersFromIndicators() {
  const selected = new Set(form.indicator_ids)
  const ids = options.value.indicators
    .filter((indicator) => selected.has(indicator.id) && indicator.caliber_id)
    .map((indicator) => indicator.caliber_id as number)
  form.caliber_ids = addIds(form.caliber_ids, ids)
}

function addAllCalibers() {
  form.caliber_ids = addIds(
    form.caliber_ids,
    options.value.calibers.map((caliber) => caliber.id),
  )
}

function goBack() {
  router.push('/datasets')
}

async function onSave() {
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) {
    tab.value = 'basic'
    return
  }
  const payload: DatasetPayload = {
    dataset_name: form.dataset_name.trim(),
    domain_code: form.domain_code || null,
    business_theme: form.business_theme.trim() || null,
    business_goal: form.business_goal.trim() || null,
    description: form.description.trim() || null,
    grain: form.grain.trim() || null,
    version: form.version.trim() || 'V0.1',
    quality_status: form.quality_status || null,
    quality_evidence: form.quality_evidence.trim() || null,
    source_model_version: form.source_model_version.trim() || null,
    application_pages: form.application_pages.trim() || null,
    owner_name: form.owner_name.trim() || null,
    asset_ids: form.asset_ids,
    indicator_ids: form.indicator_ids,
    caliber_ids: form.caliber_ids,
  }
  const code = form.dataset_code.trim()
  if (code) payload.dataset_code = code

  saving.value = true
  try {
    if (isEdit.value && datasetId.value !== null) {
      await updateDataset(datasetId.value, payload)
      ElMessage.success('保存成功')
    } else {
      const created = await createDataset(payload)
      ElMessage.success(`已创建 ${created.dataset_code}`)
    }
    router.push('/datasets')
  } finally {
    saving.value = false
  }
}

onMounted(async () => {
  loading.value = true
  try {
    const [domainList, formOptions] = await Promise.all([listDomains(), getDatasetFormOptions()])
    domains.value = domainList
    options.value = formOptions
    if (isEdit.value && datasetId.value !== null) {
      const detail = await getDataset(datasetId.value)
      form.dataset_code = detail.dataset_code
      form.dataset_name = detail.dataset_name
      form.domain_code = detail.domain_code || ''
      form.business_theme = detail.business_theme || ''
      form.business_goal = detail.business_goal || ''
      form.description = detail.description || ''
      form.grain = detail.grain || ''
      form.version = detail.version || 'V0.1'
      form.quality_status = detail.quality_status || ''
      form.quality_evidence = detail.quality_evidence || ''
      form.source_model_version = detail.source_model_version || ''
      form.application_pages = detail.application_pages || ''
      form.owner_name = detail.owner_name || ''
      form.asset_ids = detail.assets.map((a) => a.asset_id)
      form.indicator_ids = detail.indicators.map((i) => i.indicator_id)
      form.caliber_ids = detail.calibers.map((c) => c.caliber_id)
      currentStatus.value = detail.status
    }
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.publish-note {
  margin-bottom: 12px;
}
.form-tabs :deep(.el-tabs__header) {
  margin-bottom: 12px;
}
.form-tabs :deep(.el-tabs__nav-wrap) {
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: 10px;
  padding: 0 12px;
}
.form-card {
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: 10px;
  padding: 18px 18px 8px;
}
.form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0 20px;
}
.span-2 {
  grid-column: 1 / -1;
}
.field-tip {
  margin-top: 4px;
  color: var(--color-text-tertiary, #8a95a8);
  font-size: 12px;
  line-height: 1.5;
}
.picker-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 12px;
}
.tip {
  color: var(--color-text-tertiary, #8a95a8);
  font-size: 12px;
}
@media (max-width: 900px) {
  .form-grid {
    grid-template-columns: 1fr;
  }
  .span-2 {
    grid-column: auto;
  }
}
</style>
