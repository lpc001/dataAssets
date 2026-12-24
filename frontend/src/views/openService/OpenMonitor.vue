<template>
  <div v-loading="loading">
    <div class="page-header">
      <div>
        <div class="page-title">调用监控</div>
        <div class="page-sub">查看开放接口调用量、成功率、响应耗时以及限流、并发、自动降级保护触发情况</div>
      </div>
      <div class="page-actions">
        <el-button :loading="loading" @click="load">刷新</el-button>
        <el-button type="primary" plain @click="$router.push('/open-logs')">查看调用日志</el-button>
      </div>
    </div>

    <div class="metric-grid">
      <div class="metric-card">
        <div class="metric-label">今日调用量</div>
        <div class="metric-value">{{ summary.today_calls }}</div>
        <div class="metric-sub">成功 {{ summary.today_success }} · 失败 {{ summary.today_errors }}</div>
      </div>
      <div class="metric-card">
        <div class="metric-label">今日成功率</div>
        <div class="metric-value" :class="summary.success_rate >= 0.95 ? 'ok' : 'warn'">{{ percent(summary.success_rate) }}</div>
        <div class="metric-sub">按 HTTP 状态统计</div>
      </div>
      <div class="metric-card">
        <div class="metric-label">平均响应时间</div>
        <div class="metric-value">{{ summary.avg_duration_ms }}<span class="metric-unit">ms</span></div>
        <div class="metric-sub">今日全部调用</div>
      </div>
      <div class="metric-card">
        <div class="metric-label">调用方</div>
        <div class="metric-value">{{ summary.active_clients }}</div>
        <div class="metric-sub">启用中 · 降级中 {{ summary.degraded_clients }}</div>
      </div>
    </div>

    <div class="protection-grid">
      <div class="protection-card">
        <div class="protection-icon">限</div>
        <div>
          <div class="protection-label">限流拒绝</div>
          <div class="protection-value">{{ summary.rate_limited }}</div>
        </div>
      </div>
      <div class="protection-card">
        <div class="protection-icon">并</div>
        <div>
          <div class="protection-label">并发拒绝</div>
          <div class="protection-value">{{ summary.concurrency_limited }}</div>
        </div>
      </div>
      <div class="protection-card">
        <div class="protection-icon">降</div>
        <div>
          <div class="protection-label">自动降级拦截</div>
          <div class="protection-value">{{ summary.auto_degraded }}</div>
        </div>
      </div>
    </div>

    <div class="card panel timeline-panel">
      <div class="panel-title">近 24 小时调用趋势</div>
      <div v-if="maxCalls > 0" class="timeline">
        <div v-for="(p, index) in timeline" :key="p.hour" class="bar-col" :title="p.hour + '：' + p.calls + ' 次，错误 ' + p.errors + ' 次'">
          <div class="bar-wrap">
            <div class="bar" :style="{ height: barHeight(p.calls) }" :class="{ hasError: p.errors > 0 }"></div>
          </div>
          <div v-if="index % 4 === 0" class="bar-label">{{ p.hour.slice(11, 16) }}</div>
        </div>
      </div>
      <div v-else class="empty">近 24 小时暂无调用记录。</div>
    </div>

    <div class="card panel">
      <div class="panel-header">
        <div class="panel-title">调用方今日情况</div>
        <span class="muted">今日统计口径：服务器本地时间 00:00 至今</span>
      </div>
      <el-table :data="clientStats" size="small">
        <el-table-column label="调用方" min-width="220">
          <template #default="{ row }">
            <div class="client-name">{{ row.client_name }}</div>
            <div class="client-code">{{ row.client_code }}</div>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="130" align="center">
          <template #default="{ row }">
            <div class="status-cell">
              <el-tag :type="row.status === 'ACTIVE' ? 'success' : 'info'" effect="plain">{{ row.status === 'ACTIVE' ? '启用' : '停用' }}</el-tag>
              <el-tag v-if="row.is_degraded" type="danger" effect="plain">降级</el-tag>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="today_calls" label="今日调用" width="100" align="center" />
        <el-table-column prop="today_errors" label="失败" width="80" align="center" />
        <el-table-column label="平均耗时" width="110" align="center">
          <template #default="{ row }">{{ row.avg_duration_ms }} ms</template>
        </el-table-column>
        <el-table-column label="最近调用" width="170" align="center">
          <template #default="{ row }">{{ formatTime(row.last_used_at) }}</template>
        </el-table-column>
        <el-table-column label="降级截止" width="170" align="center">
          <template #default="{ row }">{{ formatTime(row.degraded_until) }}</template>
        </el-table-column>
      </el-table>
      <div v-if="!clientStats.length" class="empty">暂无调用方。</div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import {
  getOpenMonitorClients,
  getOpenMonitorSummary,
  getOpenMonitorTimeline,
  type OpenClientStat,
  type OpenMonitorSummary,
  type OpenTimelinePoint,
} from '@/api/openService'

const loading = ref(false)
const summary = ref<OpenMonitorSummary>({
  today_calls: 0,
  today_success: 0,
  today_errors: 0,
  success_rate: 0,
  avg_duration_ms: 0,
  active_clients: 0,
  degraded_clients: 0,
  rate_limited: 0,
  concurrency_limited: 0,
  auto_degraded: 0,
})
const clientStats = ref<OpenClientStat[]>([])
const timeline = ref<OpenTimelinePoint[]>([])
let timer: number | undefined

const maxCalls = computed(() => Math.max(1, ...timeline.value.map((x) => x.calls)))

function barHeight(calls: number) {
  if (calls <= 0) return '2px'
  return Math.max(4, Math.round((calls / maxCalls.value) * 80)) + 'px'
}

function percent(value: number) {
  return (value * 100).toFixed(1) + '%'
}

function formatTime(value?: string | null) {
  if (!value) return '—'
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return value
  return d.toLocaleString('zh-CN', { hour12: false })
}

async function load() {
  loading.value = true
  try {
    const [s, c, t] = await Promise.all([
      getOpenMonitorSummary(),
      getOpenMonitorClients(),
      getOpenMonitorTimeline(24),
    ])
    summary.value = s
    clientStats.value = c
    timeline.value = t
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  void load()
  timer = window.setInterval(() => void load(), 15000)
})

onBeforeUnmount(() => {
  if (timer) window.clearInterval(timer)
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
.metric-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
  margin-bottom: 14px;
}
.metric-card {
  padding: 16px;
  border: 1px solid var(--color-border);
  border-radius: 10px;
  background: var(--color-surface);
}
.metric-label {
  font-size: 12px;
  color: var(--color-text-secondary);
}
.metric-value {
  margin-top: 8px;
  font-size: 28px;
  font-weight: 700;
  color: var(--color-text);
}
.metric-value.ok {
  color: #2f9e6b;
}
.metric-value.warn {
  color: #d98b2b;
}
.metric-unit {
  margin-left: 4px;
  font-size: 13px;
  font-weight: 400;
  color: var(--color-text-secondary);
}
.metric-sub {
  margin-top: 4px;
  font-size: 12px;
  color: var(--color-text-secondary);
}
.protection-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
  margin-bottom: 16px;
}
.protection-card {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 16px;
  border: 1px solid var(--color-border);
  border-radius: 10px;
  background: linear-gradient(135deg, #f8fbff, #ffffff);
}
.protection-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  border-radius: 9px;
  background: var(--color-tint);
  color: var(--color-primary);
  font-weight: 700;
}
.protection-label {
  font-size: 12px;
  color: var(--color-text-secondary);
}
.protection-value {
  margin-top: 2px;
  font-size: 20px;
  font-weight: 700;
  color: var(--color-text);
}
.panel {
  padding: 16px 18px;
  margin-bottom: 16px;
}
.panel-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
}
.panel-title {
  font-size: 14px;
  font-weight: 600;
  margin-bottom: 12px;
  color: var(--color-text);
}
.panel-header .panel-title {
  margin-bottom: 0;
}
.timeline {
  display: flex;
  align-items: flex-end;
  gap: 6px;
  height: 130px;
  padding: 10px 4px 0;
}
.bar-col {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: flex-end;
  height: 100%;
}
.bar-wrap {
  display: flex;
  align-items: flex-end;
  justify-content: center;
  width: 100%;
  height: 90px;
  border-bottom: 1px solid var(--color-border);
}
.bar {
  width: 70%;
  max-width: 18px;
  border-radius: 4px 4px 0 0;
  background: var(--color-primary);
  transition: height 0.2s ease;
}
.bar.hasError {
  background: #e0a052;
}
.bar-label {
  margin-top: 5px;
  font-size: 10px;
  color: var(--color-text-secondary);
  white-space: nowrap;
  transform: translateX(0);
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
.status-cell {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  white-space: nowrap;
}
.muted {
  color: var(--color-text-secondary);
  font-size: 12px;
}
:deep(.el-table th.el-table__cell) {
  background: #f8fbff;
  color: var(--color-text-secondary);
  font-weight: 600;
  height: 44px;
}
:deep(.el-table td.el-table__cell) {
  height: 52px;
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
.empty {
  padding: 20px 0 6px;
  color: var(--color-text-secondary);
  font-size: 13px;
}
@media (max-width: 1100px) {
  .metric-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .protection-grid {
    grid-template-columns: 1fr;
  }
}
</style>
