<!--
  Home.vue - 首页组件

  本组件是博客的首页，包含：
  1. 手绘风格背景
  2. 左侧文章列表区域
  3. 右侧侧边栏（作者信息、公告、标签云、最新文章、网站统计）
-->

<template>
  <!-- 页面容器 -->
  <div class="blog-home">
    <!-- 手绘风格背景组件 -->
    <HandDrawnBackground />

    <!-- 页面两侧装饰 -->
    <PageDecorations />

    <!-- 主内容容器：左右两栏布局 -->
    <div class="main-container">

      <!-- ========== 左侧区域：文章列表 ========== -->
      <section class="left-section">

        <!-- Hero 区域：手账扉页序言 -->
        <section class="hero-section">
          <div class="hero-banner">
            <h1 class="hero-title">{{ siteBannerTitle }}</h1>
            <p class="hero-subtitle" :aria-label="siteBannerSubtitle">{{ typedText }}<span class="typed-cursor" aria-hidden="true">|</span></p>
            <HandDrawnDivider class="hero-divider" />
          </div>
        </section>

        <!-- 文章列表区域 -->
        <section class="posts-section">
          <h2 class="section-title">
            <HandDrawnIcon type="star" :size="32" />
            最新文章
          </h2>

          <!-- 加载状态 -->
          <div v-if="loading" class="skeleton-container">
            <HandDrawnCard v-for="i in pageSize" :key="i" class="skeleton-card">
              <n-skeleton :height="200" :width="'100%'" class="skeleton-img" />
              <div class="skeleton-meta">
                <n-skeleton :width="'60'" height="20" />
                <n-skeleton :width="'80'" height="20" />
                <n-skeleton :width="'100'" height="20" />
              </div>
              <n-skeleton :width="'60%'" height="20" />
              <n-skeleton :width="'80%'" height="16" />
              <n-skeleton :width="'40%'" height="16" />
            </HandDrawnCard>
          </div>

          <!-- 文章列表 -->
          <div v-else class="posts-grid">
            <div
              v-for="post in posts"
              :key="post.id"
              class="post-card-wrapper"
              @mouseenter="prefetchArticle(post.id)"
            >
              <HandDrawnCard
                :title="post.title"
                class="post-card"
                hover-effect
                clickable
                :aria-label="`阅读文章: ${post.title}`"
                @click="readMore(post.id)"
              >
              <!-- 文章元信息：标签和日期 -->
              <div class="post-meta">
                <n-tag v-for="tag in (post.tags || [])" :key="tag" size="small" round>
                  {{ tag }}
                </n-tag>
                <span class="post-views">{{ post.view_count || 0 }} 次阅读</span>
                <span class="post-date">{{ formatDate(post.date) }}</span>
              </div>
              <!-- 文章摘要 -->
              <p class="post-excerpt">{{ post.excerpt }}</p>
              <!-- 阅读更多按钮 -->
              <n-button quaternary @click.stop="readMore(post.id)">
                阅读更多 →
              </n-button>
            </HandDrawnCard>
            </div>
          </div>

          <!-- 空状态：无文章时显示 -->
          <div v-if="!loading && posts.length === 0" class="empty-state">
            <p>暂无文章</p>
          </div>

          <!-- 分页 -->
          <div v-if="totalCount > pageSize" class="pagination-wrapper">
            <n-pagination v-model:page="currentPage" :page-count="pageSize > 0 ? Math.ceil(totalCount / pageSize) : 0"
              :page-sizes="[5, 10, 20]" :page-size="pageSize" show-size-picker @update:page="handlePageChange"
              @update:page-size="handlePageSizeChange" />
          </div>
        </section>
      </section>

      <!-- ========== 右侧区域：侧边栏 ========== -->
      <aside class="right-section">

        <!-- 1. 作者信息卡片 -->
        <HandDrawnCard class="info-card">
          <div class="author-info">
            <div class="author-avatar">
              <HandDrawnIcon type="heart" :size="40" />
            </div>
            <div class="author-detail">
              <h3 class="author-name">{{ siteSettings.author_name }}</h3>
              <p class="author-bio">{{ siteSettings.author_bio }}</p>
              <!-- 社交链接 -->
              <div class="social-links">
                <a
                  v-if="siteSettings.github_url"
                  :href="siteSettings.github_url"
                  target="_blank"
                  rel="noopener noreferrer"
                  class="social-link"
                  title="GitHub"
                >
                  <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24"
                    fill="currentColor">
                    <path
                      d="M12 0c-6.626 0-12 5.373-12 12 0 5.302 3.438 9.8 8.207 11.387.599.111.793-.261.793-.577v-2.234c-3.338.726-4.033-1.416-4.033-1.416-.546-1.387-1.333-1.756-1.333-1.756-1.089-.745.083-.729.083-.729 1.205.084 1.839 1.237 1.839 1.237 1.07 1.834 2.807 1.304 3.492.997.107-.775.418-1.305.762-1.604-2.665-.305-5.467-1.334-5.467-5.931 0-1.311.469-2.381 1.236-3.221-.124-.303-.535-1.524.117-3.176 0 0 1.008-.322 3.301 1.23.957-.266 1.983-.399 3.003-.404 1.02.005 2.047.138 3.006.404 2.291-1.552 3.297-1.23 3.297-1.23.653 1.653.242 2.874.118 3.176.77.84 1.235 1.911 1.235 3.221 0 4.609-2.807 5.624-5.479 5.921.43.372.823 1.102.823 2.222v3.293c0 .319.192.694.801.576 4.765-1.589 8.199-6.086 8.199-11.386 0-6.627-5.373-12-12-12z" />
                  </svg>
                </a>
                <a
                  v-if="siteSettings.author_email"
                  :href="`mailto:${siteSettings.author_email}`"
                  class="social-link"
                  title="邮箱"
                >
                  <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none"
                    stroke="currentColor" stroke-width="2">
                    <path d="M4 4h16c1.1 0 2 .9 2 2v12c0 1.1-.9 2-2 2H4c-1.1 0-2-.9-2-2V6c0-1.1.9-2 2-2z" />
                    <polyline points="22,6 12,13 2,6" />
                  </svg>
                </a>
              </div>
            </div>
          </div>
        </HandDrawnCard>

        <!-- 2. 公告卡片 -->
        <HandDrawnCard class="info-card">
          <SidebarCardTitle icon="heart">公告</SidebarCardTitle>
          <p class="notice-text">
            {{ siteSettings.site_notice }}
          </p>
        </HandDrawnCard>

        <!-- 3. 标签云卡片 -->
        <HandDrawnCard class="info-card">
          <SidebarCardTitle icon="star">标签云</SidebarCardTitle>
          <div class="tags-cloud">
            <n-tag v-for="tag in allTags" :key="tag" round size="small" class="tag-item" @click="goToTag(tag)">
              {{ tag }}
            </n-tag>
          </div>
        </HandDrawnCard>

        <!-- 4. 热门文章卡片 -->
        <PopularPosts />

        <!-- 5. 近期文章 -->
        <HandDrawnCard class="info-card">
          <SidebarCardTitle icon="bookmark">近期文章</SidebarCardTitle>
          <ul v-if="recentPosts.length" class="recent-list">
            <li v-for="item in recentPosts" :key="item.id" class="recent-item">
              <router-link :to="`/article/${item.id}`" class="recent-link">{{ item.title }}</router-link>
              <span class="recent-date">{{ formatDate(item.date) }}</span>
            </li>
          </ul>
          <p v-else class="notice-text">暂无文章</p>
        </HandDrawnCard>

        <!-- 6. 站点信息 -->
        <HandDrawnCard class="info-card">
          <SidebarCardTitle>站点信息</SidebarCardTitle>
          <dl class="site-stats">
            <div class="stat-row"><dt>文章数目</dt><dd>{{ siteStats.posts }}</dd></div>
            <div class="stat-row"><dt>标签数量</dt><dd>{{ siteStats.tags }}</dd></div>
            <div class="stat-row"><dt>总浏览量</dt><dd>{{ siteStats.views }}</dd></div>
            <div class="stat-row"><dt>最后更新</dt><dd>{{ siteStats.updated || '—' }}</dd></div>
          </dl>
        </HandDrawnCard>

      </aside>
    </div>
  </div>
</template>

<script setup lang="ts">
defineOptions({
  name: 'HomePage'
})

// 从 vue 导入 Composition API 工具
import { ref, computed, onMounted, onUnmounted } from 'vue'

// 从 vue-router 导入路由功能
import { useRouter } from 'vue-router'

// 从 stores 导入博客状态管理
import { useBlogStore } from '@/stores/blog'
import { useSiteSettingsStore } from '@/stores/settings'
import { blogApi } from '@/api'

// 从 types 导入类型定义
import type { BlogPost, BlogPostListItem } from '@/types'

// 分页配置
const POSTS_PER_PAGE = 10

// 导入自定义手绘风格组件
import HandDrawnCard from '@/components/HandDrawnCard.vue'
import HandDrawnDivider from '@/components/HandDrawnDivider.vue'
import HandDrawnIcon from '@/components/HandDrawnIcon.vue'
import HandDrawnBackground from '@/components/HandDrawnBackground.vue'
import PageDecorations from '@/components/PageDecorations.vue'
import PopularPosts from '@/components/PopularPosts.vue'
import SidebarCardTitle from '@/components/SidebarCardTitle.vue'

// 导入共享工具函数
import { formatDate } from '@/utils/date'

// ========== 组合式函数 ==========

// 路由实例，用于页面跳转
const router = useRouter()

// 博客 Store 实例，用于获取文章数据
const blogStore = useBlogStore()
const siteSettingsStore = useSiteSettingsStore()
const siteSettings = computed(() => siteSettingsStore.settings)
const siteBannerTitle = computed(() =>
  siteSettings.value.site_title && siteSettings.value.site_title !== '手绘博客'
    ? `欢迎来到${siteSettings.value.site_title}`
    : '欢迎来到我的手绘博客'
)
const siteBannerSubtitle = computed(
  () => siteSettings.value.site_subtitle || '记录想法，分享技术，热爱生活'
)

// ========== 首页横幅打字效果 ==========

// 轮播标语，在站点副标题后循环
const TYPED_LINES = ['专注于一个领域，你也会成为行业大佬']
const typedText = ref(siteBannerSubtitle.value)
let typedTimer: ReturnType<typeof setTimeout> | undefined

const startTyping = () => {
  const lines = [siteBannerSubtitle.value, ...TYPED_LINES].filter(Boolean)
  // 只嬉屏或减少动效时不做轮播
  if (lines.length < 2 || window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return

  let index = 0
  let char = lines[0]!.length
  let deleting = true

  const step = () => {
    const line = lines[index]!
    char = deleting ? char - 1 : char + 1
    typedText.value = line.slice(0, char)

    let delay = deleting ? 45 : 120
    if (!deleting && char === line.length) {
      deleting = true
      delay = 1800
    } else if (deleting && char === 0) {
      deleting = false
      index = (index + 1) % lines.length
      delay = 400
    }
    typedTimer = setTimeout(step, delay)
  }

  step()
}

// ========== 侧边栏数据 ==========

const recentPosts = ref<BlogPostListItem[]>([])
const siteStats = ref({ posts: 0, tags: 0, views: 0, updated: '' })

const loadSidebarData = async () => {
  try {
    const [all, tags] = await Promise.all([blogApi.getPosts(0, 100), blogApi.getTags()])
    recentPosts.value = all.slice(0, 5)
    const latest = all.reduce((m, p) => (p.updated_at > m ? p.updated_at : m), '')
    siteStats.value = {
      posts: all.length,
      tags: tags.length,
      views: all.reduce((sum, p) => sum + (p.view_count || 0), 0),
      updated: latest ? formatDate(latest) : ''
    }
  } catch (err) {
    console.error('[sidebar] 加载失败', err)
  }
}

// ========== 生命周期 ==========

/**
 * 组件挂载时获取文章列表
 */
onMounted(async () => {
  await siteSettingsStore.fetchPublicSettings?.()
  startTyping()
  loadSidebarData()
  const configuredSize = Number(siteSettings.value.posts_per_page)
  const initialSize =
    Number.isFinite(configuredSize) && configuredSize >= 1 && configuredSize <= 50
      ? configuredSize
      : POSTS_PER_PAGE
  blogStore.fetchPosts(1, initialSize)
  updateSEO()
  try {
    const tags = typeof blogStore.fetchTags === 'function'
      ? await blogStore.fetchTags()
      : await blogApi.getTags()
    if (Array.isArray(tags) && tags.length > 0) {
      remoteTags.value = tags.map((t) => t.name)
    }
  } catch {
    // 回退到当前页文章提取的标签
  }
})

onUnmounted(() => {
  clearTimeout(typedTimer)
})

/**
 * 更新首页 SEO Meta 标签
 */
const updateSEO = () => {
  const title = '手绘博客 - 首页'
  const description = '记录想法，分享技术，热爱生活'
  const url = 'https://blog.gmlhub.top/'

  document.title = title

  const metaMap: Record<string, string> = {
    'description': description,
    'og:title': title,
    'og:description': description,
    'og:url': url,
    'og:type': 'website',
    'twitter:title': title,
    'twitter:description': description,
  }

  Object.entries(metaMap).forEach(([name, content]) => {
    const meta = document.querySelector(`meta[name="${name}"], meta[property="${name}"]`)
    if (meta) {
      meta.setAttribute('content', content)
    }
  })

  // 清除 JSON-LD（首页不需要 Article 类型）
  const scriptEl = document.getElementById('json-ld')
  if (scriptEl) {
    scriptEl.textContent = ''
  }
}

/**
 * 页码改变
 */
const handlePageChange = (page: number) => {
  blogStore.fetchPosts(page, pageSize.value)
}

/**
 * 每页数量改变
 */
const handlePageSizeChange = (size: number) => {
  blogStore.pageSize = size
  blogStore.fetchPosts(1, size)
}

// ========== 计算属性 ==========

// 从 Store 获取文章列表（响应式）
const posts = computed(() => blogStore.posts)

// 从 Store 获取加载状态（响应式）
const loading = computed(() => blogStore.loading)

// 从 Store 获取分页状态
const totalCount = computed(() => blogStore.totalCount)
const currentPage = computed(() => blogStore.currentPage)
const pageSize = computed(() => blogStore.pageSize)

const remoteTags = ref<string[]>([])

/**
 * 获取所有标签（优先全站标签列表，未加载时回退到当前页标签并去重）
 */
const allTags = computed(() => {
  if (remoteTags.value.length > 0) {
    return remoteTags.value
  }
  const tags = new Set<string>()
  posts.value.forEach((post: BlogPost) => {
    ; (post.tags || []).forEach((tag: string) => tags.add(tag))
  })
  return Array.from(tags)
})

// ========== 方法 ==========

let articleRoutePrefetched = false
const prefetchArticle = (id: number) => {
  if (!articleRoutePrefetched) {
    articleRoutePrefetched = true
    void import('@/views/Article.vue')
  }
  blogStore.prefetchPost?.(id)
}

/**
 * 阅读更多：跳转到文章详情页
 * @param id 文章 ID
 */
const readMore = (id: number) => {
  router.push(`/article/${id}`)
}

/**
 * 跳转到标签页面
 * @param tag 标签名称
 */
const goToTag = (tag: string) => {
  router.push(`/tag/${encodeURIComponent(tag)}`)
}
</script>

<style scoped>
.blog-home {
  position: relative;
  min-height: 100vh;
  padding: 20px;
}

.main-container {
  position: relative;
  z-index: 1;
  max-width: 1200px;
  margin: 0 auto;
  display: flex;
  gap: 32px;
  align-items: flex-start;
}

.left-section {
  flex: 3;
  min-width: 0;
}

.right-section {
  flex: 1.3;
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-width: 260px;
  position: sticky;
  top: 80px;
  align-self: flex-start;
}

.hero-section {
  padding: 20px 0 8px;
}

.hero-banner {
  text-align: left;
  padding: 8px 4px 12px;
}

.hero-title {
  font-family: var(--font-display);
  font-size: 2.35rem;
  font-weight: 700;
  color: var(--text-primary);
  margin: 0 0 8px 0;
  line-height: 1.25;
}

.hero-subtitle {
  font-size: 1.05rem;
  color: var(--text-secondary);
  margin: 0 0 14px 0;
}

.hero-divider {
  max-width: 320px;
}

.posts-section {
  padding: 12px 0 24px;
}

.section-title {
  display: flex;
  align-items: center;
  gap: 10px;
  font-family: var(--font-display);
  font-size: 1.65rem;
  font-weight: 700;
  color: var(--text-primary);
  margin-bottom: 20px;
}

.posts-grid {
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.post-card-wrapper {
  cursor: pointer;
}

.post-card {
  width: 100%;
}

.post-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}

.post-date {
  font-size: 0.85rem;
  color: var(--text-secondary);
  margin-left: auto;
}

.post-views {
  font-size: 0.85rem;
  color: var(--text-secondary);
}

.post-excerpt {
  color: var(--text-primary);
  line-height: 1.6;
  margin-bottom: 16px;
  display: -webkit-box;
  -webkit-line-clamp: 3;
  line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
  text-overflow: ellipsis;
}

.loading-state,
.empty-state {
  text-align: center;
  padding: 40px;
  color: var(--text-secondary);
}

.loading-state p,
.empty-state p {
  margin-top: 16px;
}

.skeleton-container {
  margin-bottom: 24px;
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.skeleton-card {
  width: 100%;
}

.skeleton-meta {
  display: flex;
  gap: 12px;
  margin-bottom: 16px;
}

/* skeleton-img 是 n-skeleton 的直接子元素，需要在 skeleton-container 下定义 */
.skeleton-container .skeleton-img {
  margin-bottom: 16px;
  border-radius: 8px;
}

.pagination-wrapper {
  display: flex;
  justify-content: center;
  margin-top: 32px;
  padding: 20px 0;
}

.info-card {
  width: 100%;
}

.author-info {
  display: flex;
  align-items: center;
  gap: 16px;
}

.author-avatar {
  width: 60px;
  height: 60px;
  border-radius: 50%;
  background: var(--code-bg);
  display: flex;
  align-items: center;
  justify-content: center;
  color: #e74c3c;
}

.author-name {
  font-size: 1.1rem;
  color: var(--text-primary);
  margin: 0 0 4px 0;
}

.author-bio {
  font-size: 0.85rem;
  color: var(--text-secondary);
  margin: 0 0 12px 0;
  line-height: 1.4;
}

.social-links {
  display: flex;
  gap: 12px;
}

.social-link {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: var(--code-bg);
  color: var(--text-secondary);
  transition: all 0.2s;
}

.social-link:hover {
  background: var(--border-color);
  color: var(--bg-primary);
  transform: translateY(-2px);
}

.notice-text {
  color: var(--text-secondary);
  line-height: 1.6;
  margin: 0;
  font-size: 0.9rem;
}

.tags-cloud {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.tag-item {
  cursor: pointer;
  transition: transform 0.2s;
}

.tag-item:hover {
  transform: scale(1.1) rotate(-2deg);
}

/* 横幅打字光标 */
.typed-cursor {
  margin-left: 2px;
  animation: typed-blink 1s steps(1) infinite;
}

@keyframes typed-blink {
  50% {
    opacity: 0;
  }
}

/* 近期文章 */
.recent-list {
  list-style: none;
  margin: 0;
  padding: 0;
}

.recent-item {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  padding: 8px 0;
  border-bottom: 1px dashed var(--border-color);
}

.recent-item:last-child {
  border-bottom: none;
  padding-bottom: 0;
}

.recent-link {
  min-width: 0;
  font-size: 0.9rem;
  line-height: 1.5;
  color: var(--text-primary);
  text-decoration: none;
}

.recent-date {
  flex-shrink: 0;
  font-size: 0.75rem;
  color: var(--text-secondary);
}

.recent-link:hover {
  color: var(--accent-color, #ff6b6b);
}

/* 站点信息 */
.site-stats {
  margin: 0;
}

.stat-row {
  display: flex;
  justify-content: space-between;
  padding: 6px 0;
  font-size: 0.9rem;
}

.stat-row dt {
  color: var(--text-secondary);
}

.stat-row dd {
  margin: 0;
  font-weight: 600;
  color: var(--text-primary);
}

/* 响应式：小屏幕将侧边栏排到文章列表下方，保留标签云与热门文章 */
@media (max-width: 768px) {
  .blog-home {
    padding: 14px;
  }

  .main-container {
    flex-direction: column;
    gap: 24px;
  }

  .hero-title {
    font-size: 1.85rem;
  }

  .right-section {
    width: 100%;
    min-width: 0;
    position: static;
  }
}
</style>
