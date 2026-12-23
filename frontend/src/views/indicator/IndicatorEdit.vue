<template>
  <div v-loading="loading">
    <div class="page-header">
      <div>
        <el-button link type="primary" @click="goBack">← 返回指标详情</el-button>
        <div class="page-title">编辑指标</div>
        <div class="page-sub mono">{{ data?.indicator_code }} · {{ data?.indicator_name }}</div>
      </div>
      <div class="page-actions">
        <el-button @click="goBack">取消</el-button>
        <el-button type="primary" :loading="saving" @click="onSave">保存</el-button>
      </div>
    </div>

    <div class="card panel edit-card">
      <div class="panel-title">指标信息</div>
      <el-alert
        v-if="data?.status === 'PUBLISHED'"
        type="warning"
        :closable="false"
        show-icon
        title="修改已发布指标保存后会退回草稿状态，需要重新发布。"
        style="margin-bottom: 14px"
      />
      <el-form label-width="120px">
        <el-form-item label="名称" required>
          <el-input v-model="form.indicator_name" />
        </el-form-item>
        <el-form-item label="定义 / 统计口径">
          <el-input
            v-model="form.indicator_def"
            type="textarea"
            :rows="3"
            placeholder="说明指标的业务含义、统计范围和统计口径"
          />
        </el-form-item>
        <el-form-item label="计算公式">
          <el-input v-model="form.formula" placeholder="如 SUM(received_amount)/SUM(receivable_amount)" />
        </el-form-item>
        <el-form-item label="单位">
          <el-select v-model="form.unit" filterable allow-create clearable style="width: 180px">
            <el-option v-for="u in UNITS" :key="u" :label="u" :value="u" />
          </el-select>
        </el-form-item>
        <el-form-item label="周期">
          <el-select v-model="form.cycle" style="width: 180px" :disabled="hasTimeDimension">
            <el-option label="日" value="日" />
            <el-option label="月" value="月" />
            <el-option label="季" value="季" />
            <el-option label="年" value="年" />
          </el-select>
          <span v-if="hasTimeDimension" class="hint">由时间维度自动确定</span>
        </el-form-item>
        <el-form-item label="责任人">
          <el-input v-model="form.owner_name" style="width: 280px" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="saving" @click="onSave">保存</el-button>
          <el-button @click="goBack">取消</el-button>
        </el-form-item>
      </el-form>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { getIndicator, updateIndicator, type IndicatorDetail } from '@/api/indicator'

const route = useRoute()
const router = useRouter()
const loading = ref(false)
const saving = ref(false)
const data = ref<IndicatorDetail | null>(null)
const UNITS = ['%', '元', 'm³', '户', '个', '次', '小时', '分钟', '秒', '元/m³']

const form = reactive({
  indicator_name: '',
  indicator_def: '',
  formula: '',
  unit: '',
  cycle: '',
  owner_name: '',
})

const hasTimeDimension = computed(() => !!data.value?.dimensions?.some((d) => d.dimension_type === 'TIME'))

async function load() {
  loading.value = true
  try {
    const detail = await getIndicator(Number(route.params.id))
    data.value = detail
    form.indicator_name = detail.indicator_name
    form.indicator_def = detail.indicator_def || ''
    form.formula = detail.formula || ''
    form.unit = detail.unit || ''
    form.cycle = detail.cycle || ''
    form.owner_name = detail.owner_name || ''
  } finally {
    loading.value = false
  }
}

function goBack() {
  router.push(`/indicators/${route.params.id}`)
}

async function onSave() {
  if (!form.indicator_name.trim()) {
    ElMessage.warning('请输入指标名称')
    return
  }
  saving.value = true
  try {
    await updateIndicator(Number(route.params.id), {
      indicator_name: form.indicator_name.trim(),
      indicator_def: form.indicator_def.trim() || null,
      formula: form.formula.trim() || null,
      unit: form.unit || null,
      cycle: hasTimeDimension.value ? data.value?.cycle || null : form.cycle || null,
      owner_name: form.owner_name.trim() || null,
    })
    ElMessage.success('已保存')
    router.push(`/indicators/${route.params.id}`)
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.edit-card {
  padding: 16px 20px;
}
.panel {
  padding: 16px 18px;
  margin-bottom: 16px;
}
.panel-title {
  font-size: 14px;
  font-weight: 600;
  margin-bottom: 12px;
}
.hint {
  margin-left: 10px;
  color: var(--color-text-tertiary, #8a95a8);
  font-size: 12px;
}
</style>
