<!--
  App.vue - 应用根组件

  本组件是整个 Vue 应用的顶层容器，包含：
  1. Naive UI 组件 Provider（配置全局手账主题和弹窗服务）
  2. 顶部导航栏（Logo、搜索框、导航链接、移动端搜索展开、主题切换）
  3. 主内容区（路由视图容器）
  4. 底部版权信息与回到顶部按钮
-->

<template>
  <!-- Skip Link - 键盘导航跳转链接 -->
  <a href="#main-content" class="skip-link">跳转到主要内容</a>

  <n-config-provider :theme-overrides="themeOverrides" :theme="naiveTheme">
    <n-message-provider>
      <n-notification-provider>
        <n-dialog-provider>
          <n-loading-bar-provider>
            <div class="blog-layout">
              <header class="header">
                <div class="header-content">
                  <router-link to="/" class="logo">
                    <HandDrawnIcon type="star" :size="26" />
                    <span>{{ siteSettingsStore.settings.site_title || '手绘博客' }}</span>
                  </router-link>

                  <div class="search-box">
                    <n-input
                      v-model:value="searchQuery"
                      placeholder="搜索文章..."
                      clearable
                      aria-label="搜索文章"
                      @keyup.enter="handleSearch"
                    >
                      <template #prefix>
                        <n-icon :component="SearchIcon" />
                      </template>
                    </n-input>
                  </div>

                  <nav class="nav" aria-label="主导航">
                    <router-link to="/" class="nav-link" exact-active-class="is-active">首页</router-link>
                    <router-link to="/archive" class="nav-link" active-class="is-active">归档</router-link>
                    <template v-if="authStore.isLoggedIn">
                      <router-link to="/admin/posts" class="nav-link" active-class="is-active">管理</router-link>
                      <n-dropdown :options="adminMenuOptions" @select="handleAdminMenuSelect">
                        <button type="button" class="nav-link nav-dropdown-btn">博主</button>
                      </n-dropdown>
                    </template>
                    <template v-else>
                      <router-link to="/admin/posts" class="nav-link" active-class="is-active">管理</router-link>
                    </template>
                    <router-link to="/about" class="nav-link" active-class="is-active">关于</router-link>

                    <div class="header-actions">
                      <n-button
                        quaternary
                        circle
                        class="mobile-search-btn"
                        :aria-expanded="mobileSearchOpen"
                        aria-label="切换搜索框"
                        @click="mobileSearchOpen = !mobileSearchOpen"
                      >
                        <template #icon>
                          <n-icon :component="SearchIcon" />
                        </template>
                      </n-button>
                      <n-button
                        quaternary
                        circle
                        class="theme-toggle"
                        :title="themeTitle"
                        :aria-label="themeTitle"
                        @click="handleThemeToggle"
                      >
                        <template #icon>
                          <n-icon :component="themeIcon" />
                        </template>
                      </n-button>
                    </div>
                  </nav>
                </div>

                <!-- 移动端可展开搜索栏 -->
                <div v-if="mobileSearchOpen" class="mobile-search-bar">
                  <n-input
                    v-model:value="searchQuery"
                    placeholder="输入关键词回车搜索..."
                    clearable
                    autofocus
                    aria-label="移动端搜索文章"
                    @keyup.enter="handleMobileSearch"
                  >
                    <template #prefix>
                      <n-icon :component="SearchIcon" />
                    </template>
                  </n-input>
                </div>
              </header>

              <!-- 主内容区域 -->
              <main id="main-content" class="main-content">
                <router-view v-slot="{ Component }">
                  <transition name="fade" mode="out-in">
                    <component :is="Component" />
                  </transition>
                </router-view>
              </main>

              <!-- 底部区域 -->
              <footer class="footer">
                <p>
                  {{ siteSettingsStore.settings.site_title || '手绘博客' }} · 墨迹与纸页 ·
                  <a href="/rss.xml" target="_blank" rel="noopener noreferrer" class="footer-rss">RSS 订阅</a>
                </p>
              </footer>

              <!-- 回到顶部按钮 -->
              <transition name="slide-up">
                <n-button
                  v-if="showBackToTop"
                  circle
                  class="back-to-top"
                  aria-label="回到顶部"
                  @click="scrollToTop"
                >
                  <template #icon>
                    <svg
                      xmlns="http://www.w3.org/2000/svg"
                      width="20"
                      height="20"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      stroke-width="2"
                      stroke-linecap="round"
                      stroke-linejoin="round"
                    >
                      <path d="M12 19V5M5 12l7-7 7 7" />
                    </svg>
                  </template>
                </n-button>
              </transition>
            </div>
          </n-loading-bar-provider>
        </n-dialog-provider>
      </n-notification-provider>
    </n-message-provider>
  </n-config-provider>
</template>

<script setup lang="ts">
import { ref, computed, h, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { NIcon, type GlobalThemeOverrides, darkTheme } from 'naive-ui'

import HandDrawnIcon from '@/components/HandDrawnIcon.vue'
import { SearchIcon, WriteIcon, LogoutIcon, SunIcon, MoonIcon, SystemIcon } from '@/components/icons'
import { useAuthStore } from '@/stores/auth'
import { useThemeStore } from '@/stores/theme'
import { useSiteSettingsStore } from '@/stores/settings'

const router = useRouter()
const authStore = useAuthStore()
const themeStore = useThemeStore()
const siteSettingsStore = useSiteSettingsStore()

const searchQuery = ref('')
const showBackToTop = ref(false)
const mobileSearchOpen = ref(false)

const handleUnauthorized = () => {
  authStore.clearSession()
  const currentPath = router.currentRoute.value.fullPath
  if (currentPath.startsWith('/admin') && !currentPath.startsWith('/admin/login')) {
    router.replace({ name: 'AdminLogin', query: { redirect: currentPath } })
  }
}

const handleScroll = () => {
  showBackToTop.value = window.scrollY > 300
}

const scrollToTop = () => {
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

onMounted(() => {
  window.addEventListener('scroll', handleScroll, { passive: true })
  window.addEventListener('auth:unauthorized', handleUnauthorized)
  void siteSettingsStore.fetchPublicSettings()
})

onUnmounted(() => {
  window.removeEventListener('scroll', handleScroll)
  window.removeEventListener('auth:unauthorized', handleUnauthorized)
})

const themeIcon = computed(() => {
  if (themeStore.theme === 'system') return SystemIcon
  return themeStore.isDark ? MoonIcon : SunIcon
})

const themeTitle = computed(() => {
  if (themeStore.theme === 'light') return '当前浅色模式（点击切换深色）'
  if (themeStore.theme === 'dark') return '当前深色模式（点击切换跟随系统）'
  return '当前跟随系统（点击切换浅色）'
})

const handleThemeToggle = () => {
  themeStore.toggleTheme()
}

const adminMenuOptions = [
  {
    label: '写文章',
    key: 'write',
    icon: () => h(NIcon, null, { default: () => h(WriteIcon) })
  },
  { type: 'divider', key: 'd1' },
  {
    label: '退出登录',
    key: 'logout',
    icon: () => h(NIcon, null, { default: () => h(LogoutIcon) })
  }
]

const handleAdminMenuSelect = (key: string) => {
  switch (key) {
    case 'write':
      router.push('/admin/posts/new')
      break
    case 'logout':
      authStore.logout()
      break
  }
}

const handleSearch = () => {
  if (searchQuery.value.trim()) {
    router.push({ path: '/search', query: { q: searchQuery.value.trim() } })
  }
}

const handleMobileSearch = () => {
  if (searchQuery.value.trim()) {
    mobileSearchOpen.value = false
    handleSearch()
  }
}

/**
 * 全局主题配置 - 随亮/暗模式动态适配
 */
const themeOverrides = computed<GlobalThemeOverrides>(() => {
  const dark = themeStore.isDark
  return {
    common: {
      primaryColor: dark ? '#e07a5f' : '#2c3a47',
      primaryColorHover: dark ? '#eb947d' : '#c2593f',
      primaryColorPressed: dark ? '#c96247' : '#1b2631',
      borderRadius: '6px',
      fontFamily: "-apple-system, BlinkMacSystemFont, 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', sans-serif",
      fontFamilyMono: "'JetBrains Mono', 'Fira Code', Consolas, monospace"
    },
    Button: {
      borderRadiusMedium: '8px 10px 6px 8px',
      borderRadiusSmall: '6px 8px 4px 6px',
      fontWeight: '600'
    },
    Card: {
      borderRadius: '10px 12px 8px 10px'
    },
    Input: {
      borderRadius: '8px 6px 8px 6px'
    },
    Tag: {
      borderRadius: '6px 4px 6px 4px'
    }
  }
})

const naiveTheme = computed(() => (themeStore.isDark ? darkTheme : null))
</script>

<style>
:root {
  --bg-primary: #fbf9f4;
  --bg-secondary: #f2ede2;
  --text-primary: #1f2937;
  --text-secondary: #5c6672;
  --border-color: #2c3a47;
  --border-subtle: rgba(44, 58, 71, 0.16);
  --card-bg: #fffdf8;
  --header-bg: rgba(251, 249, 244, 0.9);
  --shadow-color: rgba(44, 58, 71, 0.18);
  --code-bg: #f3efe6;
  --blockquote-bg: #f6f1e7;
  --accent-color: #c2593f;
  --accent-secondary: #2b6cb0;
  --dot-color: rgba(44, 58, 71, 0.08);
  --font-display: 'Caveat', 'Noto Serif SC', 'Songti SC', Georgia, serif;
  --font-body: -apple-system, BlinkMacSystemFont, 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', sans-serif;
  --font-mono: 'JetBrains Mono', 'Fira Code', Consolas, monospace;
}

html.dark {
  --bg-primary: #12161f;
  --bg-secondary: #192030;
  --text-primary: #ece8df;
  --text-secondary: #9aa5b5;
  --border-color: #64748b;
  --border-subtle: rgba(148, 163, 184, 0.2);
  --card-bg: #1e2638;
  --header-bg: rgba(18, 22, 31, 0.9);
  --shadow-color: rgba(0, 0, 0, 0.35);
  --code-bg: #0f141e;
  --blockquote-bg: #172032;
  --accent-color: #e07a5f;
  --accent-secondary: #63b3ed;
  --dot-color: rgba(148, 163, 184, 0.09);
}

* {
  box-sizing: border-box;
}

body {
  margin: 0;
  padding: 0;
  font-family: var(--font-body);
  color: var(--text-primary);
  background-color: var(--bg-primary);
  -webkit-font-smoothing: antialiased;
  transition: background-color 0.25s ease, color 0.25s ease;
}

.blog-layout {
  min-height: 100vh;
  background-color: var(--bg-primary);
  background-image:
    radial-gradient(var(--dot-color) 1.1px, transparent 1.1px),
    linear-gradient(180deg, var(--bg-primary) 0%, var(--bg-secondary) 100%);
  background-size: 22px 22px, 100% 100%;
  transition: background-color 0.25s ease;
}

.header {
  background: var(--header-bg);
  backdrop-filter: blur(8px);
  border-bottom: 2px solid var(--border-color);
  position: sticky;
  top: 0;
  z-index: 100;
  transition: background-color 0.25s ease, border-color 0.25s ease;
}

.header-content {
  max-width: 1200px;
  margin: 0 auto;
  padding: 12px 20px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 20px;
}

.logo {
  display: flex;
  align-items: center;
  gap: 8px;
  text-decoration: none;
  color: var(--text-primary);
  font-family: var(--font-display);
  font-size: 1.45rem;
  font-weight: 700;
  letter-spacing: 0.02em;
  flex-shrink: 0;
  transition: color 0.2s ease;
}

.logo:hover {
  color: var(--accent-color);
}

.search-box {
  flex: 1;
  max-width: 340px;
}

.nav {
  display: flex;
  gap: 20px;
  align-items: center;
}

.nav-link {
  position: relative;
  text-decoration: none;
  color: var(--text-secondary);
  font-size: 0.96rem;
  font-weight: 600;
  padding: 4px 2px;
  white-space: nowrap;
  transition: color 0.2s ease;
}

.nav-link:hover {
  color: var(--text-primary);
}

.nav-link.is-active {
  color: var(--text-primary);
}

.nav-link.is-active::after {
  content: '';
  position: absolute;
  left: -2px;
  right: -2px;
  bottom: -2px;
  height: 3px;
  background: var(--accent-color);
  border-radius: 2px;
  transform: rotate(-1deg);
}

.nav-dropdown-btn {
  background: transparent;
  border: none;
  cursor: pointer;
  font-family: inherit;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 4px;
}

.mobile-search-btn {
  display: none;
}

.mobile-search-bar {
  display: none;
  padding: 0 16px 12px;
}

.main-content {
  min-height: calc(100vh - 130px);
}

.footer {
  background: var(--card-bg);
  color: var(--text-secondary);
  border-top: 1.5px dashed var(--border-subtle);
  text-align: center;
  padding: 20px;
  position: relative;
  z-index: 10;
  transition: background-color 0.25s ease, color 0.25s ease;
}

.footer p {
  margin: 0;
  font-family: var(--font-display);
  font-size: 1.05rem;
}

.footer-rss {
  color: var(--accent-color);
  text-decoration: none;
  font-weight: 600;
}

.footer-rss:hover {
  text-decoration: underline;
}

.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.2s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}

html.dark .article-content :deep(pre .copy-btn) {
  background: rgba(255, 255, 255, 0.08);
  color: #a1a1aa;
}

html.dark .article-content :deep(pre .copy-btn:hover) {
  background: rgba(255, 255, 255, 0.16);
  color: #ece8df;
}

/* ========== Markdown 代码高亮、表格与任务列表全局样式 ========== */
.markdown-body .hljs {
  color: #24292f;
}
.markdown-body .hljs-comment,
.markdown-body .hljs-quote {
  color: #6e7781;
  font-style: italic;
}
.markdown-body .hljs-keyword,
.markdown-body .hljs-selector-tag,
.markdown-body .hljs-subst {
  color: #cf222e;
}
.markdown-body .hljs-string,
.markdown-body .hljs-doctag,
.markdown-body .hljs-regexp {
  color: #0a3069;
}
.markdown-body .hljs-title,
.markdown-body .hljs-section,
.markdown-body .hljs-selector-id {
  color: #8250df;
}
.markdown-body .hljs-number,
.markdown-body .hljs-literal,
.markdown-body .hljs-variable,
.markdown-body .hljs-template-variable {
  color: #0550ae;
}
.markdown-body .hljs-attr,
.markdown-body .hljs-attribute,
.markdown-body .hljs-builtin-name,
.markdown-body .hljs-type {
  color: #953800;
}

html.dark .markdown-body .hljs {
  color: #e6edf3;
}
html.dark .markdown-body .hljs-comment,
html.dark .markdown-body .hljs-quote {
  color: #8b949e;
}
html.dark .markdown-body .hljs-keyword,
html.dark .markdown-body .hljs-selector-tag,
html.dark .markdown-body .hljs-subst {
  color: #ff7b72;
}
html.dark .markdown-body .hljs-string,
html.dark .markdown-body .hljs-doctag,
html.dark .markdown-body .hljs-regexp {
  color: #a5d6ff;
}
html.dark .markdown-body .hljs-title,
html.dark .markdown-body .hljs-section,
html.dark .markdown-body .hljs-selector-id {
  color: #d2a8ff;
}
html.dark .markdown-body .hljs-number,
html.dark .markdown-body .hljs-literal,
html.dark .markdown-body .hljs-variable,
html.dark .markdown-body .hljs-template-variable {
  color: #79c0ff;
}
html.dark .markdown-body .hljs-attr,
html.dark .markdown-body .hljs-attribute,
html.dark .markdown-body .hljs-builtin-name,
html.dark .markdown-body .hljs-type {
  color: #ffa657;
}

.markdown-body .table-wrapper {
  width: 100%;
  overflow-x: auto;
  margin: 16px 0;
}

.markdown-body table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.95rem;
}

.markdown-body th,
.markdown-body td {
  border: 1px solid var(--border-subtle);
  padding: 8px 12px;
  text-align: left;
}

.markdown-body th {
  background: var(--bg-secondary);
  font-weight: 700;
}

.markdown-body .task-list {
  list-style: none;
  padding-left: 4px;
}

.markdown-body .task-item {
  display: flex;
  align-items: baseline;
  gap: 8px;
}

.markdown-body .task-checkbox {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 16px;
  height: 16px;
  border: 1.5px solid var(--border-color);
  border-radius: 3px;
  font-size: 11px;
  line-height: 1;
  flex-shrink: 0;
}

.markdown-body .task-checkbox.is-checked {
  background: var(--accent-color);
  border-color: var(--accent-color);
  color: #fff;
}

/* ========== Skip Link 样式 ========== */
.skip-link {
  position: absolute;
  top: -100px;
  left: 50%;
  transform: translateX(-50%);
  background: var(--border-color);
  color: #fff;
  padding: 10px 20px;
  border-radius: 8px;
  z-index: 10000;
  text-decoration: none;
  font-weight: 600;
  transition: top 0.25s;
}

.skip-link:focus {
  top: 10px;
  outline: 3px solid var(--accent-color);
  outline-offset: 2px;
}

/* ========== 全局焦点样式 ========== */
:focus-visible {
  outline: 2.5px solid var(--accent-color);
  outline-offset: 2px;
}

.back-to-top {
  position: fixed;
  bottom: 32px;
  right: 32px;
  z-index: 100;
  background: var(--card-bg) !important;
  color: var(--text-primary) !important;
  border: 1.5px solid var(--border-color) !important;
  box-shadow: 3px 3px 0 var(--border-color);
}

.slide-up-enter-active,
.slide-up-leave-active {
  transition: all 0.25s ease;
}

.slide-up-enter-from,
.slide-up-leave-to {
  opacity: 0;
  transform: translateY(16px);
}

/* ========== 移动端响应式样式 ========== */
@media (max-width: 768px) {
  .header-content {
    padding: 10px 14px;
    gap: 10px;
  }

  .logo {
    font-size: 1.2rem;
  }

  .search-box {
    display: none;
  }

  .mobile-search-btn {
    display: inline-flex;
  }

  .mobile-search-bar {
    display: block;
  }

  .nav {
    gap: 12px;
  }

  .nav-link {
    font-size: 0.9rem;
  }

  .back-to-top {
    bottom: 20px;
    right: 20px;
  }
}

@media (max-width: 440px) {
  .logo span {
    display: none;
  }

  .nav {
    gap: 10px;
  }
}

@media (prefers-reduced-motion: reduce) {
  *,
  *::before,
  *::after {
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
    scroll-behavior: auto !important;
  }
}
</style>
