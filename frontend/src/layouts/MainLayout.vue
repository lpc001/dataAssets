<template>
  <div class="layout">
    <aside class="sidebar" :class="{ collapsed: sidebarCollapsed }">
      <div class="logo">
        <img v-if="brand.logo" :src="brand.logo" class="logo-img" alt="logo" />
        <span v-else class="drop"></span>
        <span class="logo-text">{{ brand.parts.head }}<b>{{ brand.parts.tail }}</b></span>
      </div>
      <template v-for="g in visibleGroups" :key="g.name">
        <button
          type="button"
          class="nav-group"
          :aria-expanded="!isGroupCollapsed(g.name)"
          @click="toggleGroup(g.name)"
        >
          <span class="nav-group-label">{{ g.name }}</span>
          <span class="nav-group-count">{{ g.items.length }}</span>
          <span class="nav-group-arrow" :class="{ open: !isGroupCollapsed(g.name) }"></span>
        </button>
        <template v-if="!isGroupCollapsed(g.name)">
          <router-link
            v-for="item in g.items"
            :key="item.path"
            :to="item.path"
            class="nav-item"
            :class="{ active: $route.path.startsWith(item.path) }"
            :title="sidebarCollapsed ? item.title : undefined"
          >
            <span class="nav-icon">{{ item.icon }}</span>
            <span class="nav-text">{{ item.title }}</span>
          </router-link>
        </template>
      </template>
    </aside>
    <div class="main">
      <header class="topbar">
        <div class="topbar-left">
          <button
            type="button"
            class="sidebar-toggle"
            :title="sidebarCollapsed ? '展开菜单' : '折叠菜单'"
            :aria-label="sidebarCollapsed ? '展开菜单' : '折叠菜单'"
            @click="toggleSidebar"
          >
            ☰
          </button>
          <span class="crumb">{{ brand.name || '水务指标平台' }}</span>
        </div>
        <div class="user-area">
          <span class="avatar">{{ avatarText }}</span>
          <span class="user-name">{{ auth.me?.full_name || auth.me?.username }}</span>
          <el-button text @click="openProfile">我的资料</el-button>
          <el-button text @click="onLogout">退出登录</el-button>
        </div>
      </header>
      <main class="content">
        <router-view />
      </main>
    </div>

    <!-- 我的资料 -->
    <el-dialog v-model="profileVisible" title="我的资料" width="440px">
      <el-form :model="profileForm" label-width="90px" @submit.prevent>
        <el-form-item label="登录账号">
          <span class="mono">{{ auth.me?.username }}</span>
        </el-form-item>
        <el-form-item label="所属组织">
          <span>{{ auth.me?.org_name || '—' }}</span>
        </el-form-item>
        <el-form-item label="角色">
          <span>{{ auth.me?.roles?.join('、') || '—' }}</span>
        </el-form-item>
        <el-form-item label="姓名">
          <el-input v-model="profileForm.name" maxlength="30" />
        </el-form-item>
        <el-form-item label="密码">
          <el-button link type="primary" @click="openChangePassword">修改密码</el-button>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="profileVisible = false">取消</el-button>
        <el-button type="primary" :loading="profileSaving" @click="onSaveProfile">保存</el-button>
      </template>
    </el-dialog>

    <!-- 修改密码 -->
    <el-dialog v-model="pwdVisible" title="修改密码" width="440px">
      <el-form label-width="96px" @submit.prevent>
        <el-form-item label="旧密码">
          <el-input v-model="pwdForm.old_password" type="password" show-password placeholder="当前密码" />
        </el-form-item>
        <el-form-item label="新密码">
          <el-input v-model="pwdForm.new_password" type="password" show-password placeholder="至少 6 位" />
        </el-form-item>
        <el-form-item label="确认新密码">
          <el-input v-model="pwdForm.confirm_password" type="password" show-password />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="pwdVisible = false">取消</el-button>
        <el-button type="primary" :loading="pwdSaving" @click="onSavePassword">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { updateMe } from '@/api/auth'
import { useAuthStore } from '@/stores/auth'
import { useBrandStore } from '@/stores/brand'

const router = useRouter()
const auth = useAuthStore()
const brand = useBrandStore()

interface MenuItem {
  path: string
  title: string
  icon: string
  group: string
  anyPerm?: string[]
}

const allMenus: MenuItem[] = [
  { path: '/map', title: '数据全景', icon: '景', group: '数据资产', anyPerm: ['ast:catalog'] },
  { path: '/datasource', title: '数据源管理', icon: '源', group: '数据资产', anyPerm: ['ast:datasource'] },
  { path: '/resources', title: '资源池', icon: '池', group: '数据资产', anyPerm: ['ast:catalog'] },
  { path: '/catalog', title: '资产目录', icon: '目', group: '数据资产', anyPerm: ['ast:catalog'] },
  { path: '/domains', title: '数据域', icon: '域', group: '数据资产', anyPerm: ['ast:catalog'] },
  { path: '/indicators', title: '指标中心', icon: '指', group: '数据资产', anyPerm: ['ast:indicator'] },
  { path: '/datasets', title: '主题数据集', icon: '集', group: '数据资产', anyPerm: ['ast:dataset'] },
  { path: '/open-api-docs', title: '接口文档', icon: '档', group: '对外服务', anyPerm: ['ast:dataset'] },
  { path: '/open-clients', title: '调用方与授权', icon: '方', group: '对外服务', anyPerm: ['ast:dataset'] },
  { path: '/open-monitor', title: '调用监控', icon: '监', group: '对外服务', anyPerm: ['ast:dataset'] },
  { path: '/open-logs', title: '调用日志', icon: '志', group: '对外服务', anyPerm: ['ast:dataset'] },
  { path: '/open-api', title: '接口联调', icon: '调', group: '对外服务', anyPerm: ['ast:dataset'] },
  {
    path: '/organizations',
    title: '组织管理',
    icon: '组',
    group: '系统管理',
    anyPerm: ['system:org', 'system:user', 'system:role'],
  },
  { path: '/users', title: '用户管理', icon: '用', group: '系统管理', anyPerm: ['system:user'] },
  { path: '/roles', title: '角色管理', icon: '角', group: '系统管理', anyPerm: ['system:role'] },
  { path: '/brand', title: '品牌设置', icon: '品', group: '系统管理', anyPerm: ['system:brand'] },
]

const visibleGroups = computed(() => {
  const groups: { name: string; items: MenuItem[] }[] = []
  for (const item of allMenus) {
    if (item.anyPerm && !auth.hasAnyPerm(item.anyPerm)) continue
    let g = groups.find((x) => x.name === item.group)
    if (!g) {
      g = { name: item.group, items: [] }
      groups.push(g)
    }
    g.items.push(item)
  }
  return groups
})

const avatarText = computed(() => (auth.me?.full_name || auth.me?.username || '·').slice(0, 1))

const SIDEBAR_KEY = 'platform_sidebar_collapsed'
const CLOSED_GROUPS_KEY = 'platform_sidebar_closed_groups'
const sidebarCollapsed = ref(localStorage.getItem(SIDEBAR_KEY) === '1')
const collapsedGroups = ref<string[]>(
  (() => {
    try {
      const value = JSON.parse(localStorage.getItem(CLOSED_GROUPS_KEY) || '[]')
      return Array.isArray(value) ? value : []
    } catch {
      return []
    }
  })(),
)

function toggleSidebar() {
  sidebarCollapsed.value = !sidebarCollapsed.value
  localStorage.setItem(SIDEBAR_KEY, sidebarCollapsed.value ? '1' : '0')
}

function isGroupCollapsed(name: string) {
  return collapsedGroups.value.includes(name)
}

function toggleGroup(name: string) {
  if (collapsedGroups.value.includes(name)) {
    collapsedGroups.value = collapsedGroups.value.filter((item) => item !== name)
  } else {
    collapsedGroups.value = [...collapsedGroups.value, name]
  }
  localStorage.setItem(CLOSED_GROUPS_KEY, JSON.stringify(collapsedGroups.value))
}

onMounted(() => {
  auth.ensureMe()
  brand.load()
})

const profileVisible = ref(false)
const profileSaving = ref(false)
const profileForm = reactive({ name: '' })

function openProfile() {
  profileForm.name = auth.me?.full_name || ''
  profileVisible.value = true
}

async function onSaveProfile() {
  const payload: { name?: string } = {}
  if (profileForm.name && profileForm.name !== (auth.me?.full_name || '')) {
    payload.name = profileForm.name
  }
  if (!payload.name) {
    ElMessage.info('没有需要保存的修改')
    return
  }
  profileSaving.value = true
  try {
    await updateMe(payload)
    ElMessage.success('已保存')
    profileVisible.value = false
    await auth.loadMe()
  } finally {
    profileSaving.value = false
  }
}

const pwdVisible = ref(false)
const pwdSaving = ref(false)
const pwdForm = reactive({ old_password: '', new_password: '', confirm_password: '' })

function openChangePassword() {
  pwdForm.old_password = ''
  pwdForm.new_password = ''
  pwdForm.confirm_password = ''
  pwdVisible.value = true
}

async function onSavePassword() {
  if (!pwdForm.old_password) {
    ElMessage.warning('请输入旧密码')
    return
  }
  if (pwdForm.new_password.length < 6) {
    ElMessage.warning('新密码至少 6 位')
    return
  }
  if (pwdForm.new_password !== pwdForm.confirm_password) {
    ElMessage.warning('两次输入的新密码不一致')
    return
  }
  pwdSaving.value = true
  try {
    // 旧密码由后端在保存时校验，不一致会返回 400「原密码不正确」
    await updateMe({ old_password: pwdForm.old_password, new_password: pwdForm.new_password })
    ElMessage.success('密码已修改，下次登录请使用新密码')
    pwdVisible.value = false
  } finally {
    pwdSaving.value = false
  }
}

function onLogout() {
  auth.logout()
  router.push('/login')
}
</script>

<style scoped>
.layout {
  display: flex;
  height: 100%;
}
.sidebar {
  width: 236px;
  background: linear-gradient(180deg, #ffffff 0%, #f7fbff 100%);
  border-right: 1px solid var(--color-border);
  padding: 18px 0 16px;
  display: flex;
  flex-direction: column;
  flex-shrink: 0;
  overflow-x: hidden;
  overflow-y: auto;
  transition: width 0.2s ease;
  box-shadow: 2px 0 18px rgba(10, 132, 255, 0.04);
}
.sidebar.collapsed {
  width: 72px;
}
.sidebar.collapsed .logo {
  padding: 0 0 18px;
  margin: 0 10px 4px;
  justify-content: center;
}
.sidebar.collapsed .logo-text,
.sidebar.collapsed .nav-group,
.sidebar.collapsed .nav-text {
  display: none;
}
.sidebar.collapsed .nav-item {
  justify-content: center;
  padding: 9px 0;
  margin: 2px 10px;
  gap: 0;
}
.logo {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 16px;
  font-weight: 700;
  color: var(--color-text);
  padding: 2px 16px 18px;
  margin: 0 10px 4px;
  border-bottom: 1px solid var(--color-border);
}
.logo-text {
  white-space: nowrap;
  letter-spacing: 0.01em;
}
.logo b {
  color: var(--color-primary);
}
.drop {
  width: 14px;
  height: 14px;
  border-radius: 50% 50% 50% 0;
  background: var(--gradient-primary);
  transform: rotate(-45deg);
}
.nav-group {
  margin: 14px 10px 6px;
  padding: 7px 10px;
  width: calc(100% - 20px);
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: #8ea4b8;
  font: inherit;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.04em;
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  text-align: left;
  transition: background 0.15s ease, color 0.15s ease;
}
.nav-group:hover {
  color: var(--color-primary);
  background: var(--color-tint);
}
.nav-group-label {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.nav-group-count {
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  border-radius: 999px;
  background: #eef6fe;
  color: #7c98b0;
  font-size: 10px;
  font-weight: 500;
  line-height: 18px;
  text-align: center;
}
.nav-group-arrow {
  margin-left: auto;
  width: 6px;
  height: 6px;
  border-right: 1.5px solid currentColor;
  border-bottom: 1.5px solid currentColor;
  transform: rotate(-45deg);
  transition: transform 0.18s ease;
  opacity: 0.7;
  flex-shrink: 0;
}
.nav-group-arrow.open {
  transform: rotate(45deg);
  margin-top: -3px;
}
.nav-item {
  position: relative;
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 2px 10px;
  padding: 9px 10px;
  color: var(--color-text-secondary);
  text-decoration: none;
  font-size: 14px;
  border-radius: 10px;
  transition: background 0.15s ease, color 0.15s ease;
}
.nav-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  border-radius: 8px;
  background: #eef6fe;
  color: var(--color-primary);
  font-size: 12px;
  font-weight: 600;
  flex-shrink: 0;
  transition: background 0.15s ease, color 0.15s ease;
}
.nav-text {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.nav-item:hover {
  color: var(--color-primary);
  background: #f2f9ff;
}
.nav-item.active {
  color: var(--color-primary);
  background: linear-gradient(90deg, #e6f3ff 0%, #f5faff 100%);
  font-weight: 600;
}
.nav-item.active::before {
  content: '';
  position: absolute;
  left: 0;
  top: 9px;
  bottom: 9px;
  width: 3px;
  border-radius: 0 3px 3px 0;
  background: var(--color-primary);
}
.nav-item.active .nav-icon {
  background: #d6eaff;
}
.main {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.topbar {
  height: 56px;
  background: var(--color-surface);
  border-bottom: 1px solid var(--color-border);
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 24px;
}
.topbar-left {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}
.sidebar-toggle {
  width: 30px;
  height: 30px;
  border: 1px solid var(--color-border);
  border-radius: 8px;
  background: var(--color-surface);
  color: var(--color-text-secondary);
  cursor: pointer;
  font-size: 14px;
  line-height: 1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}
.sidebar-toggle:hover {
  color: var(--color-primary);
  border-color: var(--color-primary);
}
.crumb {
  font-size: 13px;
  color: var(--color-text-secondary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.user-area {
  display: flex;
  align-items: center;
  gap: 10px;
}
.user-name {
  font-size: 13px;
  color: var(--color-text);
}
.avatar {
  width: 30px;
  height: 30px;
  border-radius: 50%;
  background: var(--gradient-primary);
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  font-size: 13px;
}
.content {
  flex: 1;
  overflow-y: auto;
  padding: 24px;
}
.mono {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
}
/* 品牌 Logo */
.logo-img {
  width: 30px;
  height: 30px;
  object-fit: contain;
  border-radius: 8px;
  flex: none;
}
</style>
