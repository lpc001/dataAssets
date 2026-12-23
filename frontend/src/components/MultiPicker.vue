<template>
  <div class="multi-picker">
    <div class="picker-toolbar">
      <el-input v-model="keyword" :placeholder="searchPlaceholder" clearable />
      <span class="picker-selected">已选 <b>{{ modelValue.length }}</b> / {{ items.length }}</span>
      <el-button text type="primary" :disabled="!modelValue.length" @click="clear">清空</el-button>
    </div>
    <div class="picker-body">
      <template v-for="group in groups" :key="group.label">
        <div class="group-row">
          <el-checkbox
            :model-value="groupState(group).all"
            :indeterminate="groupState(group).indeterminate"
            @change="onGroupChange(group, $event)"
          >
            <b>{{ group.label }}</b>
          </el-checkbox>
          <span class="group-count">{{ group.items.length }}</span>
        </div>
        <div class="items-grid">
          <el-checkbox
            v-for="item in group.items"
            :key="item.id"
            :model-value="isSelected(item.id)"
            @change="onItemChange(item.id, $event)"
          >
            <span class="item-label">{{ item.label }}</span>
            <span v-if="item.sublabel" class="item-sub">{{ item.sublabel }}</span>
          </el-checkbox>
        </div>
      </template>
      <el-empty v-if="!groups.length" :description="emptyText" :image-size="52" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'

interface PickerItem {
  id: number
  label: string
  sublabel?: string
  groupLabel?: string
}

interface PickerGroup {
  label: string
  items: PickerItem[]
}

const props = withDefaults(
  defineProps<{
    modelValue: number[]
    items: PickerItem[]
    searchPlaceholder?: string
    emptyText?: string
  }>(),
  {
    searchPlaceholder: '搜索',
    emptyText: '没有可选项目',
  },
)

const emit = defineEmits<{
  (e: 'update:modelValue', value: number[]): void
}>()

const keyword = ref('')

const filteredItems = computed(() => {
  const q = keyword.value.trim().toLowerCase()
  if (!q) return props.items
  return props.items.filter((item) =>
    `${item.label} ${item.sublabel ?? ''} ${item.groupLabel ?? ''}`.toLowerCase().includes(q),
  )
})

const groups = computed<PickerGroup[]>(() => {
  const map = new Map<string, PickerGroup>()
  for (const item of filteredItems.value) {
    const label = item.groupLabel || '其他'
    let group = map.get(label)
    if (!group) {
      group = { label, items: [] }
      map.set(label, group)
    }
    group.items.push(item)
  }
  return [...map.values()]
})

function isSelected(id: number) {
  return props.modelValue.includes(id)
}

function groupState(group: PickerGroup) {
  const selected = group.items.filter((item) => props.modelValue.includes(item.id)).length
  const all = group.items.length > 0 && selected === group.items.length
  return { all, indeterminate: selected > 0 && !all }
}

function emitSelected(next: Set<number>) {
  const ordered = props.items.filter((item) => next.has(item.id)).map((item) => item.id)
  for (const id of next) {
    if (!ordered.includes(id)) ordered.push(id)
  }
  emit('update:modelValue', ordered)
}

function onItemChange(id: number, checked: unknown) {
  const next = new Set(props.modelValue)
  if (Boolean(checked)) next.add(id)
  else next.delete(id)
  emitSelected(next)
}

function onGroupChange(group: PickerGroup, checked: unknown) {
  const next = new Set(props.modelValue)
  for (const item of group.items) {
    if (Boolean(checked)) next.add(item.id)
    else next.delete(item.id)
  }
  emitSelected(next)
}

function clear() {
  emit('update:modelValue', [])
}
</script>

<style scoped>
.multi-picker {
  border: 1px solid var(--color-border);
  border-radius: 10px;
  background: #fbfdff;
  overflow: hidden;
}
.picker-toolbar {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-bottom: 1px solid var(--color-border);
  background: var(--color-surface);
}
.picker-toolbar .el-input {
  max-width: 320px;
}
.picker-selected {
  margin-left: auto;
  color: var(--color-text-secondary);
  font-size: 13px;
}
.picker-selected b {
  color: var(--color-primary, #1684ff);
}
.picker-body {
  max-height: 440px;
  overflow-y: auto;
  padding: 10px 14px 14px;
}
.group-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 0 6px;
  border-bottom: 1px dashed var(--color-border);
}
.group-row :deep(.el-checkbox__label) {
  color: var(--color-text);
}
.group-count {
  color: var(--color-text-tertiary, #8a95a8);
  font-size: 12px;
}
.items-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 4px 16px;
  padding: 8px 0 10px 2px;
}
.items-grid :deep(.el-checkbox) {
  height: auto;
  min-height: 28px;
  margin-right: 0;
  align-items: flex-start;
  white-space: normal;
}
.items-grid :deep(.el-checkbox__label) {
  display: flex;
  flex-direction: column;
  white-space: normal;
  line-height: 1.4;
  gap: 1px;
}
.item-label {
  color: var(--color-text);
}
.item-sub {
  color: var(--color-text-tertiary, #8a95a8);
  font-size: 11px;
  font-family: Consolas, 'Courier New', monospace;
  word-break: break-all;
}
@media (max-width: 800px) {
  .items-grid {
    grid-template-columns: 1fr;
  }
  .picker-toolbar {
    flex-wrap: wrap;
  }
  .picker-selected {
    margin-left: 0;
  }
}
</style>
