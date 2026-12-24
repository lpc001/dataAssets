<template>
  <div v-loading="loading">
    <div class="page-header">
      <div>
        <div class="page-title">接口文档</div>
        <div class="page-sub">查看开放接口清单、鉴权 Header、请求参数、返回参数和调用示例</div>
      </div>
      <div class="page-actions">
        <el-button :loading="loading" @click="load">刷新</el-button>
        <el-button type="primary" plain @click="$router.push('/open-api')">去接口联调</el-button>
      </div>
    </div>

    <div class="summary-grid">
      <div class="summary-card">
        <div class="summary-label">可调用接口</div>
        <div class="summary-value">{{ catalog?.endpoint_count ?? 0 }}<span class="summary-unit">个</span></div>
        <div class="summary-sub">已发布数据集只读接口</div>
      </div>
      <div class="summary-card">
        <div class="summary-label">鉴权方式</div>
        <div class="summary-value small">X-API-Key</div>
        <div class="summary-sub">也支持 Authorization: Bearer</div>
      </div>
      <div class="summary-card">
        <div class="summary-label">请求追踪</div>
        <div class="summary-value small">X-Request-Id</div>
        <div class="summary-sub">可选传入，响应头返回</div>
      </div>
      <div class="summary-card">
        <div class="summary-label">数据范围</div>
        <div class="summary-value small">已发布 + 已授权</div>
        <div class="summary-sub">实时查询 water_dw，不含写接口</div>
      </div>
    </div>

    <div class="card base-card">
      <div class="base-line">
        <span class="base-label">服务地址</span>
        <code class="base-url">{{ catalog?.base_url || '—' }}</code>
        <el-button link type="primary" :disabled="!catalog?.base_url" @click="copyText(catalog?.base_url || '', '服务地址')">复制</el-button>
      </div>
      <div class="base-line">
        <span class="base-label">鉴权 Header</span>
        <code>{{ catalog?.auth_header || 'X-API-Key' }}: &lt;API Key&gt; 或 Authorization: Bearer &lt;API Key&gt;</code>
        <span class="base-hint">API Key 在“调用方与授权”中创建和轮换</span>
      </div>
    </div>

    <div class="docs-shell">
      <aside class="endpoint-nav card">
        <div class="nav-head">
          <span class="nav-title">接口目录</span>
          <span class="nav-count">{{ catalog?.endpoint_count ?? 0 }} 个</span>
        </div>
        <button
          v-for="ep in catalog?.endpoints || []"
          :key="ep.id"
          type="button"
          class="endpoint-item"
          :class="{ active: selectedId === ep.id }"
          @click="selectedId = ep.id"
        >
          <span class="endpoint-top">
            <el-tag size="small" :type="ep.method === 'GET' ? 'info' : 'warning'" effect="plain">{{ ep.method }}</el-tag>
            <span class="endpoint-title">{{ ep.title }}</span>
          </span>
          <code class="endpoint-path">{{ ep.path }}</code>
        </button>
      </aside>

      <section v-if="selected" class="doc-detail card">
        <div class="doc-head">
          <div class="doc-head-main">
            <div class="doc-title-line">
              <el-tag :type="selected.method === 'GET' ? 'info' : 'warning'" effect="plain">{{ selected.method }}</el-tag>
              <code class="doc-path">{{ selected.path }}</code>
            </div>
            <div class="doc-title">{{ selected.title }}</div>
            <div class="doc-desc">{{ selected.description }}</div>
            <div class="doc-meta">
              <span>响应类型：<code>{{ selected.response_type }}</code></span>
              <span>鉴权：<code>{{ catalog?.auth_header || 'X-API-Key' }}</code></span>
              <span>只读接口</span>
            </div>
          </div>
          <div class="doc-actions">
            <el-button size="small" @click="copyText(curlExample, '调用示例')">复制调用示例</el-button>
            <el-button size="small" type="primary" plain @click="$router.push('/open-api')">在线调试</el-button>
          </div>
        </div>

        <div class="doc-block">
          <h3>请求说明</h3>
          <div v-for="section in requestSections" :key="section.key" class="param-section">
            <div class="section-title">{{ section.title }}</div>
            <el-table :data="section.rows" size="small" border>
              <el-table-column prop="name" label="参数名" min-width="180">
                <template #default="{ row }"><code>{{ row.name }}</code></template>
              </el-table-column>
              <el-table-column prop="location" label="位置" width="90" align="center">
                <template #default="{ row }">{{ locationLabel(row.location) }}</template>
              </el-table-column>
              <el-table-column label="必填" width="90" align="center">
                <template #default="{ row }">
                  <el-tag size="small" :type="requiredTag(row).type" effect="plain">{{ requiredTag(row).text }}</el-tag>
                </template>
              </el-table-column>
              <el-table-column prop="type" label="类型" width="150">
                <template #default="{ row }"><code>{{ row.type }}</code></template>
              </el-table-column>
              <el-table-column prop="example" label="示例" min-width="160">
                <template #default="{ row }"><code v-if="row.example">{{ row.example }}</code><span v-else class="muted">—</span></template>
              </el-table-column>
              <el-table-column prop="description" label="说明" min-width="260" />
            </el-table>
          </div>
        </div>

        <div class="doc-block">
          <h3>请求示例</h3>
          <div class="example-tabs">
            <span class="example-label">cURL</span>
          </div>
          <pre class="code-block">{{ curlExample }}</pre>
          <template v-if="selected.request_example">
            <div class="example-tabs second">
              <span class="example-label">JSON 请求体</span>
            </div>
            <pre class="code-block">{{ selected.request_example }}</pre>
          </template>
        </div>

        <div class="doc-block">
          <h3>返回参数</h3>
          <el-table :data="selected.response_fields" size="small" border max-height="380">
            <el-table-column prop="name" label="字段" min-width="220">
              <template #default="{ row }"><code>{{ row.name }}</code></template>
            </el-table-column>
            <el-table-column prop="type" label="类型" width="170">
              <template #default="{ row }"><code>{{ row.type }}</code></template>
            </el-table-column>
            <el-table-column prop="description" label="说明" min-width="280" />
          </el-table>
        </div>

        <div class="doc-block">
          <h3>返回示例</h3>
          <pre class="code-block">{{ selected.response_example }}</pre>
        </div>

        <div class="doc-block">
          <h3>错误码</h3>
          <el-table :data="selected.error_codes" size="small" border>
            <el-table-column prop="status" label="HTTP 状态" width="100" align="center">
              <template #default="{ row }"><el-tag size="small" :type="row.status >= 500 ? 'danger' : row.status >= 400 ? 'warning' : 'success'" effect="plain">{{ row.status }}</el-tag></template>
            </el-table-column>
            <el-table-column prop="code" label="错误码" width="200">
              <template #default="{ row }"><code>{{ row.code }}</code></template>
            </el-table-column>
            <el-table-column prop="description" label="说明" min-width="320" />
          </el-table>
        </div>

        <div v-if="selected.notes.length" class="doc-block notes-block">
          <h3>调用说明</h3>
          <ul class="notes-list">
            <li v-for="note in selected.notes" :key="note">{{ note }}</li>
          </ul>
        </div>
      </section>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { getOpenApiCatalog, type OpenApiCatalog, type OpenApiEndpointDoc } from '@/api/openApiDocs'

const loading = ref(false)
const catalog = ref<OpenApiCatalog | null>(null)
const selectedId = ref('')

const selected = computed<OpenApiEndpointDoc | undefined>(() =>
  catalog.value?.endpoints.find((ep) => ep.id === selectedId.value),
)

const requestSections = computed(() => {
  const ep = selected.value
  if (!ep) return []
  const sections: { key: string; title: string; rows: any[] }[] = []
  if (ep.headers.length) sections.push({ key: 'headers', title: '公共请求 Headers', rows: ep.headers })
  if (ep.path_params.length) sections.push({ key: 'path', title: '路径参数', rows: ep.path_params })
  if (ep.query_params.length) sections.push({ key: 'query', title: '查询参数', rows: ep.query_params })
  if (ep.body_fields.length) sections.push({ key: 'body', title: '请求体参数', rows: ep.body_fields })
  return sections
})

const curlExample = computed(() => {
  const ep = selected.value
  if (!ep || !catalog.value) return ''
  let body = ep.request_example || ''
  if (body) {
    try {
      body = JSON.stringify(JSON.parse(body))
    } catch {
      body = body.replace(/\s+/g, ' ')
    }
  }
  const lines = ['curl -X ' + ep.method, '  -H "X-API-Key: <API Key>"']
  if (body) {
    lines.push('  -H "Content-Type: application/json"')
    lines.push("  -d '" + body.replace(/'/g, "'\\''") + "'")
  }
  lines.push('  "' + catalog.value.base_url + ep.path + '"')
  return lines.join('\n')
})

function locationLabel(location: string) {
  return { header: 'Header', path: '路径', query: 'Query', body: 'Body' }[location] || location
}

function requiredTag(row: { required: boolean; name: string; location: string }) {
  if (row.required) return { type: 'danger' as const, text: '必填' }
  if (row.location === 'header' && ['X-API-Key', 'Authorization'].includes(row.name)) {
    return { type: 'warning' as const, text: '二选一' }
  }
  return { type: 'info' as const, text: '可选' }
}

function copyText(text: string, label: string) {
  if (!text) return
  navigator.clipboard
    .writeText(text)
    .then(() => ElMessage.success(label + '已复制'))
    .catch(() => ElMessage.error('复制失败，请手动复制'))
}

async function load() {
  loading.value = true
  try {
    catalog.value = await getOpenApiCatalog()
    if (!catalog.value.endpoints.some((ep) => ep.id === selectedId.value)) {
      selectedId.value = catalog.value.endpoints[0]?.id || ''
    }
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : '加载接口文档失败')
  } finally {
    loading.value = false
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
.summary-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
  margin-bottom: 14px;
}
.summary-card {
  padding: 14px 16px;
  border: 1px solid var(--color-border);
  border-radius: 10px;
  background: var(--color-surface);
}
.summary-label {
  font-size: 12px;
  color: var(--color-text-secondary);
}
.summary-value {
  margin-top: 6px;
  font-size: 24px;
  font-weight: 700;
  color: var(--color-text);
}
.summary-value.small {
  font-size: 16px;
  line-height: 32px;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
}
.summary-unit {
  margin-left: 4px;
  font-size: 13px;
  font-weight: 400;
  color: var(--color-text-secondary);
}
.summary-sub {
  margin-top: 4px;
  font-size: 12px;
  color: var(--color-text-secondary);
}
.base-card {
  padding: 12px 16px;
  margin-bottom: 14px;
}
.base-line {
  display: flex;
  align-items: center;
  gap: 10px;
  min-height: 32px;
}
.base-label {
  width: 82px;
  flex: none;
  font-size: 12px;
  color: var(--color-text-secondary);
}
.base-line code {
  font-size: 12px;
  color: var(--color-text);
}
.base-url {
  color: var(--color-primary) !important;
}
.base-hint {
  margin-left: 4px;
  font-size: 12px;
  color: var(--color-text-secondary);
}
.docs-shell {
  display: grid;
  grid-template-columns: 290px minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}
.endpoint-nav {
  padding: 14px 12px;
  position: sticky;
  top: 0;
}
.nav-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 6px 10px;
}
.nav-title {
  font-size: 14px;
  font-weight: 600;
}
.nav-count {
  padding: 2px 8px;
  border-radius: 10px;
  background: var(--color-tint);
  color: var(--color-primary);
  font-size: 11px;
}
.endpoint-item {
  display: block;
  width: 100%;
  margin-bottom: 6px;
  padding: 10px 10px 9px;
  border: 1px solid transparent;
  border-radius: 8px;
  background: transparent;
  text-align: left;
  cursor: pointer;
  transition: background 0.15s ease, border-color 0.15s ease;
}
.endpoint-item:hover {
  background: #f5f9ff;
}
.endpoint-item.active {
  border-color: var(--color-primary);
  background: #f1f8ff;
}
.endpoint-top {
  display: flex;
  align-items: center;
  gap: 8px;
}
.endpoint-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--color-text);
}
.endpoint-path {
  display: block;
  margin-top: 6px;
  font-size: 11px;
  line-height: 1.5;
  color: var(--color-text-secondary);
  word-break: break-all;
}
.doc-detail {
  padding: 18px 20px;
  min-width: 0;
}
.doc-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
  padding-bottom: 16px;
  border-bottom: 1px solid var(--color-border);
}
.doc-title-line {
  display: flex;
  align-items: center;
  gap: 8px;
}
.doc-path {
  font-size: 14px;
  color: var(--color-text);
  word-break: break-all;
}
.doc-title {
  margin-top: 10px;
  font-size: 18px;
  font-weight: 700;
  color: var(--color-text);
}
.doc-desc {
  margin-top: 6px;
  color: var(--color-text-secondary);
  font-size: 13px;
  line-height: 1.7;
}
.doc-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  margin-top: 10px;
  font-size: 12px;
  color: var(--color-text-secondary);
}
.doc-actions {
  display: flex;
  gap: 8px;
  flex: none;
}
.doc-block {
  margin-top: 20px;
}
.doc-block h3 {
  margin: 0 0 10px;
  font-size: 14px;
  font-weight: 600;
  color: var(--color-text);
}
.param-section {
  margin-bottom: 12px;
}
.section-title {
  margin: 8px 0 6px;
  font-size: 12px;
  font-weight: 600;
  color: var(--color-text-secondary);
}
.example-tabs {
  display: flex;
  align-items: center;
  margin-bottom: 6px;
}
.example-tabs.second {
  margin-top: 12px;
}
.example-label {
  padding: 2px 8px;
  border-radius: 5px;
  background: var(--color-tint);
  color: var(--color-primary);
  font-size: 11px;
}
.code-block {
  margin: 0;
  padding: 12px 14px;
  border-radius: 8px;
  background: #0f2233;
  color: #d9f4ff;
  font-size: 12px;
  line-height: 1.7;
  white-space: pre-wrap;
  word-break: break-word;
  overflow: auto;
}
.notes-block {
  padding: 12px 14px;
  border-radius: 8px;
  background: #f8fbff;
  border: 1px solid var(--color-border);
}
.notes-block h3 {
  margin-bottom: 6px;
}
.notes-list {
  margin: 0;
  padding-left: 18px;
  color: var(--color-text-secondary);
  font-size: 13px;
  line-height: 1.8;
}
.muted {
  color: var(--color-text-secondary);
  font-size: 12px;
}
code {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 12px;
}
:deep(.el-table th.el-table__cell) {
  background: #f8fbff;
  color: var(--color-text-secondary);
  font-weight: 600;
}
@media (max-width: 1100px) {
  .summary-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .docs-shell {
    grid-template-columns: 1fr;
  }
  .endpoint-nav {
    position: static;
  }
  .doc-head {
    flex-direction: column;
  }
}
</style>
