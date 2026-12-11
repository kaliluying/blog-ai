<!--
  Article.vue - 文章详情页组件

  本组件用于展示单篇文章的完整内容，包括：
  1. 文章标题和元信息（标签、日期）
  2. Markdown 格式的文章内容渲染
  3. 代码块复制功能
  4. 文章目录（TOC）
  5. 加载状态、错误状态和不存在状态的友好提示
-->

<template>
  <!-- 页面容器 -->
  <div class="article-page">
    <!-- 顶部阅读进度条 -->
    <div
      v-if="post"
      class="reading-progress"
      :style="{ width: `${readingProgress}%` }"
      aria-hidden="true"
    ></div>

    <!-- 图片放大预览 -->
    <Teleport to="body">
      <div
        v-if="zoomSrc"
        class="image-zoom"
        role="dialog"
        aria-modal="true"
        :aria-label="zoomAlt || '图片预览'"
        @click="closeZoom"
      >
        <button type="button" class="image-zoom-close" aria-label="关闭预览" @click.stop="closeZoom">
          ×
        </button>
        <img :src="zoomSrc" :alt="zoomAlt" @click.stop />
      </div>
    </Teleport>

    <!-- 手绘风格背景 -->
    <HandDrawnBackground />

    <!-- 页面两侧装饰 -->
    <PageDecorations />

    <!-- 文章容器 -->
    <div class="article-container">

      <!-- 1. 加载状态 -->
      <div v-if="loading" class="skeleton-container">
        <HandDrawnCard>
          <div class="skeleton-content">
            <n-skeleton :width="150" height="40" class="skeleton-title" />
            <div class="skeleton-meta">
              <n-skeleton :width="60" height="24" />
              <n-skeleton :width="80" height="24" />
              <n-skeleton :width="100" height="24" />
            </div>
            <div class="skeleton-body">
              <n-skeleton :width="'100%'" height="20" />
              <n-skeleton :width="'95%'" height="20" />
              <n-skeleton :width="'90%'" height="20" />
              <n-skeleton :width="'60%'" height="20" />
              <n-skeleton :width="'100%'" height="20" />
              <n-skeleton :width="'85%'" height="20" />
            </div>
          </div>
        </HandDrawnCard>
      </div>

      <!-- 2. 错误状态 -->
      <div v-else-if="error" class="error-state">
        <HandDrawnCard title="加载失败">
          <p>{{ error }}</p>
          <n-button type="primary" @click="fetchPost">重试</n-button>
        </HandDrawnCard>
      </div>

      <!-- 3. 文章内容 -->
      <template v-else-if="post">
        <div class="article-layout">
          <!-- 左侧：文章主体 -->
          <div class="article-main">
            <HandDrawnCard class="article-card" :hover-effect="false">
              <!-- 文章头部：标题和元信息 -->
              <div class="article-header">
                <n-button quaternary @click="handleBack" class="back-btn" aria-label="返回上一页">
                  ← 返回
                </n-button>
                <h1 class="article-title">{{ post.title }}</h1>
                <div class="article-meta">
                  <!-- 标签列表 -->
                  <n-tag v-for="tag in (post.tags || [])" :key="tag" size="small" round>
                    {{ tag }}
                  </n-tag>
                  <!-- 阅读量 -->
                  <span class="article-views">{{ post.view_count || 0 }} 次阅读</span>
                  <!-- 点赞 -->
                  <button
                    class="meta-btn"
                    :class="{ liked }"
                    :disabled="likePending"
                    :aria-pressed="liked"
                    :aria-label="liked ? '取消点赞' : '点赞'"
                    @click="handleToggleLike"
                  >
                    <span class="like-icon" aria-hidden="true">{{ liked ? '♥' : '♡' }}</span>
                    <span>{{ likeCount }}</span>
                  </button>
                  <!-- 下载 Markdown -->
                  <button
                    class="meta-btn"
                    type="button"
                    title="下载本文 Markdown"
                    aria-label="下载本文 Markdown"
                    @click="handleDownloadMarkdown"
                  >
                    <span aria-hidden="true">⤓</span>
                    <span>下载</span>
                  </button>
                  <!-- 预计阅读时间 -->
                  <span class="article-reading-time">约 {{ readingTimeMinutes }} 分钟读完</span>
                  <!-- 发布日期 -->
                  <span class="article-date">{{ formatDate(post.date) }}</span>
                </div>
              </div>

              <!-- 移动端/平板折叠式目录 -->
              <details v-if="headings.length > 0" class="mobile-toc">
                <summary class="mobile-toc-summary">文章目录（{{ headings.length }} 节）</summary>
                <ul class="mobile-toc-list">
                  <li
                    v-for="heading in headings"
                    :key="heading.id"
                    :class="['mobile-toc-item', `level-${heading.level}`]"
                    @click="scrollToHeading(heading.id)"
                  >
                    {{ heading.text }}
                  </li>
                </ul>
              </details>

              <!-- 文章内容：使用 v-html 渲染 Markdown 转换后的 HTML（已消毒） -->
              <div class="article-content markdown-body" ref="contentRef" v-html="safeContent"></div>
            </HandDrawnCard>

            <!-- 版权声明 -->
            <aside class="post-copyright" aria-label="版权声明">
              <p class="copyright-line">
                <strong>{{ authorName }}</strong> · 发表于 {{ formatDate(post.date) }}
              </p>
              <p class="copyright-line">
                本文链接：
                <a :href="articleUrl" rel="noopener">{{ articleUrl }}</a>
              </p>
              <p class="copyright-note">版权协议：CC BY-NC-SA 4.0 · 转载请注明作者与出处</p>
            </aside>

            <!-- 上一篇 / 下一篇导航 -->
            <nav v-if="adjacentPosts.prev || adjacentPosts.next" class="adjacent-nav" aria-label="上下篇导航">
              <div
                v-if="adjacentPosts.prev"
                class="adjacent-item prev"
                tabindex="0"
                @click="router.push(`/article/${adjacentPosts.prev.id}`)"
                @keydown.enter="router.push(`/article/${adjacentPosts.prev.id}`)"
              >
                <span class="adjacent-label">← 上一篇</span>
                <span class="adjacent-title">{{ adjacentPosts.prev.title }}</span>
              </div>
              <div v-else class="adjacent-spacer"></div>
              <div
                v-if="adjacentPosts.next"
                class="adjacent-item next"
                tabindex="0"
                @click="router.push(`/article/${adjacentPosts.next.id}`)"
                @keydown.enter="router.push(`/article/${adjacentPosts.next.id}`)"
              >
                <span class="adjacent-label">下一篇 →</span>
                <span class="adjacent-title">{{ adjacentPosts.next.title }}</span>
              </div>
            </nav>

            <RelatedPosts v-if="post && post.tags && post.tags.length > 0" :post-id="post.id" :tags="post.tags" />

            <!-- 评论区域 -->
            <CommentSection
              :post-id="postId"
              :comments="comments"
              :sort-order="commentSortOrder"
              @refresh="fetchComments"
              @sort-change="handleCommentSortChange"
            />
          </div>

          <!-- 右侧：目录和侧边栏 -->
          <aside class="article-sidebar">
            <TableOfContents :headings="headings" :active-id="activeHeadingId" @select="scrollToHeading" />
            <ArticleSidebar :tags="post?.tags || []" />
          </aside>
        </div>
      </template>

      <!-- 4. 文章不存在状态 -->
      <div v-else class="not-found">
        <HandDrawnCard title="文章不存在">
          <p>抱歉，您要查看的文章不存在。</p>
          <n-button type="primary" @click="router.push('/')">
            返回首页
          </n-button>
        </HandDrawnCard>
      </div>

    </div>
  </div>
</template>

<script setup lang="ts">
// 从 vue 导入 Composition API 工具
import { ref, computed, onMounted, watch, onUnmounted, nextTick } from 'vue'

// 从 VueUse 导入 Intersection Observer
import { useIntersectionObserver } from '@vueuse/core'

// 从 vue-router 导入路由功能
import { useRoute, useRouter } from 'vue-router'

// 导入自定义手绘风格组件
import HandDrawnCard from '@/components/HandDrawnCard.vue'
import HandDrawnBackground from '@/components/HandDrawnBackground.vue'
import PageDecorations from '@/components/PageDecorations.vue'

// 导入 API 和工具函数
import { blogApi, commentApi, likeApi } from '@/api'
import type { BlogPost, Comment, AdjacentPostsResponse } from '@/types'
import { renderMarkdownWithCodeSafe } from '@/utils/markdown'
import { formatDate } from '@/utils/date'
import { navigateBack } from '@/utils/navigation'

// 导入博客 Store（用于记录浏览）
import { useBlogStore } from '@/stores/blog'
import { useSiteSettingsStore } from '@/stores/settings'

// 导入评论组件
import CommentSection from '@/components/CommentSection.vue'

// 导入目录组件
import TableOfContents from '@/components/TableOfContents.vue'

// 导入相关文章组件
import RelatedPosts from '@/components/RelatedPosts.vue'

// 导入侧边栏组件
import ArticleSidebar from '@/components/ArticleSidebar.vue'

// 导入代码复制 Composable
import { useCodeCopy } from '@/composables/useCodeCopy'

// ========== 组件配置 ==========

defineOptions({
  name: 'ArticlePage'
})

// ========== 组合式函数 ==========

// 路由参数（获取文章 ID）
const route = useRoute()

// 路由实例（用于页面导航）
const router = useRouter()

// 安全返回上一页（直接链接进入时兜底回首页）
const handleBack = () => navigateBack(router, '/')

// 博客 Store 实例（用于记录浏览）
const blogStore = useBlogStore()

// 代码复制 Composable 实例
const { setupCopyButtons, cleanupCopyButtons } = useCodeCopy()

// ========== 响应式状态 ==========

// 文章内容区域的 DOM 引用
const contentRef = ref<HTMLElement | null>(null)

// 站点配置（作者名用于版权声明）
const siteSettingsStore = useSiteSettingsStore()
const authorName = computed(() => siteSettingsStore.settings.author_name || '博主')

// 图片放大预览
const zoomSrc = ref<string | null>(null)
const zoomAlt = ref('')

const closeZoom = () => {
  zoomSrc.value = null
}

const handleContentClick = (event: MouseEvent) => {
  const target = event.target as HTMLElement
  if (target.tagName !== 'IMG' || !target.closest('.article-content')) return
  // 图片在链接内时保留跳转行为
  if (target.closest('a')) return
  const el = target as HTMLImageElement
  const src = el.currentSrc || el.src || el.dataset.src
  if (!src) return
  zoomSrc.value = src
  zoomAlt.value = el.alt || ''
}

const handleZoomKeydown = (event: KeyboardEvent) => {
  if (event.key === 'Escape') closeZoom()
}

watch(zoomSrc, (value) => {
  document.body.style.overflow = value ? 'hidden' : ''
})

// 从路由参数获取文章 ID（转为数字类型）
const postId = computed(() => Number(route.params.id))

// 文章规范链接（版权声明用）
const articleUrl = computed(() => `https://blog.gmlhub.top/article/${postId.value}`)

// 文章数据（可为 null）
const post = ref<BlogPost | null>(null)

// 加载状态
const loading = ref(false)

// 错误信息（可为 null）
const error = ref<string | null>(null)

// 评论列表
const comments = ref<Comment[]>([])

// 点赞状态
const liked = ref(false)
const likeCount = ref(0)
const likePending = ref(false)

// 上下篇导航
const adjacentPosts = ref<AdjacentPostsResponse>({ prev: null, next: null })

// 评论排序方式
const commentSortOrder = ref<'newest' | 'oldest'>('newest')

// 目录标题列表
const headings = ref<Array<{ id: string; text: string; level: number }>>([])

// 当前高亮的标题 ID
const activeHeadingId = ref<string>('')

// 顶部阅读进度（0 - 100）
const readingProgress = ref(0)

const updateReadingProgress = () => {
  const scrollTop = window.scrollY
  const docHeight = document.documentElement.scrollHeight - window.innerHeight
  if (docHeight <= 0) {
    readingProgress.value = 0
    return
  }
  readingProgress.value = Math.min(100, Math.max(0, (scrollTop / docHeight) * 100))
}

const readingTimeMinutes = computed(() => {
  const raw = (post.value?.content || '').replace(/```[\s\S]*?```/g, ' ').trim()
  if (!raw) return 1
  return Math.max(1, Math.ceil(raw.length / 350))
})

// 滚动观察器
let scrollObserver: IntersectionObserver | null = null

// 懒加载观察者清理
const lazyImageStops: (() => void)[] = []

// ========== TOC 方法 ==========

/**
 * 提取文章中的标题
 */
const extractHeadings = () => {
  if (!contentRef.value) return

  headings.value = []
  const elements = contentRef.value.querySelectorAll('h1, h2, h3')

  elements.forEach((el, index) => {
    const id = `heading-${index}`
    el.id = id
    headings.value.push({
      id,
      text: el.textContent || '',
      level: parseInt(el.tagName.charAt(1))
    })
  })
}

/**
 * 设置滚动观察器
 */
const setupScrollObserver = () => {
  // 断开之前的观察器
  if (scrollObserver) {
    scrollObserver.disconnect()
  }

  scrollObserver = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          activeHeadingId.value = entry.target.id
        }
      })
    },
    {
      rootMargin: '-80px 0px -70% 0px',
      threshold: 0
    }
  )

  headings.value.forEach(h => {
    const el = document.getElementById(h.id)
    if (el) scrollObserver?.observe(el)
  })
}

/**
 * 滚动到指定标题
 */
const scrollToHeading = (id: string) => {
  const el = document.getElementById(id)
  if (el) {
    const top = el.getBoundingClientRect().top + window.scrollY - 80
    window.scrollTo({ top, behavior: 'smooth' })
  }
}

/**
 * 清理滚动观察器
 */
const cleanupScrollObserver = () => {
  if (scrollObserver) {
    scrollObserver.disconnect()
    scrollObserver = null
  }
}

// ========== 懒加载方法 ==========

/**
 * 设置图片懒加载
 * 使用 IntersectionObserver 监听图片进入视口
 */
const setupLazyImages = () => {
  if (!contentRef.value) return

  const images = contentRef.value.querySelectorAll('img')
  images.forEach((img) => {
    const { stop } = useIntersectionObserver(
      img,
      ([entry]) => {
        if (entry?.isIntersecting) {
          const dataSrc = img.getAttribute('data-src')
          if (dataSrc) {
            img.src = dataSrc
            img.removeAttribute('data-src')
          }
          stop()
        }
      },
      { threshold: 0.1 }
    )
    lazyImageStops.push(stop)
  })
}

/**
 * 清理懒加载观察者
 */
const cleanupLazyImages = () => {
  lazyImageStops.forEach(stop => stop())
  lazyImageStops.length = 0
}

// ========== 方法 ==========

/**
 * 获取文章评论
 */
const fetchComments = async () => {
  try {
    comments.value = await commentApi.getComments(postId.value, commentSortOrder.value)
  } catch (e) {
    console.error('获取评论失败:', e)
    comments.value = []
  }
}

/**
 * 更新文章页面 SEO Meta 标签和 JSON-LD
 */
const updateSEO = () => {
  if (!post.value) return

  const title = `${post.value.title} - 手绘博客`
  const description = post.value.excerpt || ''
  const url = `https://blog.gmlhub.top/article/${post.value.id}`

  // 更新 title
  document.title = title

  // 更新 Meta 标签
  const metaMap: Record<string, string> = {
    'description': description,
    'og:title': title,
    'og:description': description,
    'og:url': url,
    'og:type': 'article',
    'article:published_time': post.value.date,
    'article:modified_time': post.value.updated_at || post.value.date,
    'twitter:title': title,
    'twitter:description': description,
  }

  if (post.value.tags && post.value.tags.length > 0) {
    post.value.tags.forEach((tag, index) => {
      metaMap[`article:tag:${index}`] = tag
    })
  }

  Object.entries(metaMap).forEach(([name, content]) => {
    let meta = document.querySelector(`meta[name="${name}"], meta[property="${name}"]`)
    if (!meta) {
      meta = document.createElement('meta')
      if (name.startsWith('og:') || name.startsWith('twitter:') || name.startsWith('article:')) {
        meta.setAttribute('property', name)
      } else {
        meta.setAttribute('name', name)
      }
      document.head.appendChild(meta)
    }
    meta.setAttribute('content', content)
  })

  // 更新 canonical
  const canonical = document.querySelector('link[rel="canonical"]')
  if (canonical) {
    canonical.setAttribute('href', url)
  }

  // 更新 JSON-LD
  const jsonLd = {
    '@context': 'https://schema.org',
    '@type': 'Article',
    'headline': post.value.title,
    'description': description,
    'datePublished': post.value.date,
    'dateModified': post.value.updated_at || post.value.date,
    'author': {
      '@type': 'Person',
      'name': '博主大大'
    },
    'publisher': {
      '@type': 'Organization',
      'name': '手绘博客',
      'url': 'https://blog.gmlhub.top/'
    },
    'url': url,
    'keywords': post.value.tags?.join(', ') || ''
  }

  const scriptEl = document.getElementById('json-ld')
  if (scriptEl) {
    scriptEl.textContent = JSON.stringify(jsonLd)
  }
}

/**
 * 处理评论排序变化
 */
const handleCommentSortChange = (order: 'newest' | 'oldest') => {
  commentSortOrder.value = order
  fetchComments()
}

/**
 * 获取文章详情
 * 从后端 API 获取单篇文章的数据
 */
const fetchPost = async () => {
  error.value = null
  const currentPostId = postId.value
  const cachedPost = blogStore.getCachedPost?.(currentPostId)

  if (cachedPost) {
    post.value = cachedPost
    loading.value = false
    updateSEO()
    await nextTick()
    requestAnimationFrame(() => {
      if (contentRef.value) {
        setupCopyButtons(contentRef.value)
        extractHeadings()
        setupScrollObserver()
        setupLazyImages()
      }
    })
  } else {
    loading.value = true
  }

  try {
    const [postResult, commentsResult, adjacentResult, likesResult] = await Promise.allSettled([
      cachedPost
        ? Promise.resolve(cachedPost)
        : (blogStore.loadPostDetail ? blogStore.loadPostDetail(currentPostId) : blogApi.getPost(currentPostId)),
      commentApi.getComments(currentPostId, commentSortOrder.value),
      blogApi.getAdjacentPosts(currentPostId),
      likeApi.getLikes(currentPostId),
    ])

    if (postResult.status === 'rejected') {
      throw postResult.reason
    }

    comments.value = commentsResult.status === 'fulfilled' ? commentsResult.value : []
    adjacentPosts.value =
      adjacentResult.status === 'fulfilled' ? adjacentResult.value : { prev: null, next: null }
    if (likesResult.status === 'fulfilled') {
      liked.value = likesResult.value.liked
      likeCount.value = likesResult.value.count
    }

    if (!cachedPost) {
      post.value = postResult.value
      updateSEO()
      loading.value = false
      await nextTick()
      requestAnimationFrame(() => {
        if (contentRef.value) {
          setupCopyButtons(contentRef.value)
          extractHeadings()
          setupScrollObserver()
          setupLazyImages()
        }
      })
    }

    // 异步记录阅读量，不阻塞正文渲染
    blogStore.recordAndGetViewCount(currentPostId).then((newViewCount) => {
      if (post.value && post.value.id === currentPostId && newViewCount > 0) {
        post.value.view_count = newViewCount
      }
    })
  } catch (e) {
    error.value = '获取文章失败'
    console.error(e)
    post.value = null
    loading.value = false
  }
}

/**
 * 安全渲染后的内容（计算属性）
 * 使用共享的 Markdown 渲染函数并消毒 HTML
 * 当 post 变化时自动重新渲染
 */
const safeContent = computed(() => {
  const html = renderMarkdownWithCodeSafe(post.value?.content || '')
  // 将外部图片的 src 转为 data-src（保留 base64 图片的 src）
  return html.replace(/<img([^>]*?)\ssrc="(https?:\/\/[^"]+)"/g, '<img$1 data-src="$2"')
})

/**
 * 点赞/取消点赞
 */
const handleToggleLike = async () => {
  if (likePending.value) return
  likePending.value = true
  try {
    const result = await likeApi.toggleLike(postId.value)
    liked.value = result.liked
    likeCount.value = result.count
  } catch (e) {
    console.error('点赞失败', e)
  } finally {
    likePending.value = false
  }
}

/**
 * 下载当前文章为 Markdown 文件（带简单 frontmatter）
 */
const handleDownloadMarkdown = () => {
  const p = post.value
  if (!p) return
  const frontmatter = [
    '---',
    `title: "${(p.title || '').replace(/"/g, '\\"')}"`,
    `date: ${(p.date || '').slice(0, 10)}`,
    (p.tags || []).length ? `tags: [${p.tags.join(', ')}]` : '',
    '---',
    '',
  ]
    .filter((line) => line !== '')
    .join('\n')
  const blob = new Blob([frontmatter + (p.content || '')], {
    type: 'text/markdown;charset=utf-8',
  })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = `${(p.title || 'article').replace(/[\\/:*?"<>|]/g, '-')}.md`
  link.click()
  URL.revokeObjectURL(url)
}

// ========== 生命周期 ==========

// 组件挂载时获取文章
onMounted(async () => {
  window.addEventListener('scroll', updateReadingProgress, { passive: true })
  document.addEventListener('click', handleContentClick)
  document.addEventListener('keydown', handleZoomKeydown)
  siteSettingsStore.fetchPublicSettings()
  await fetchPost()  // fetchPost 内部会调用 recordView
  updateReadingProgress()
})

// 监听路由参数变化（文章 ID 变化时清理旧资源并重新获取）
watch(() => route.params.id, async () => {
  if (contentRef.value) {
    cleanupCopyButtons(contentRef.value)
  }
  cleanupScrollObserver()
  cleanupLazyImages()
  headings.value = []
  activeHeadingId.value = ''
  adjacentPosts.value = { prev: null, next: null }
  liked.value = false
  likeCount.value = 0
  post.value = null  // 先清空文章，确保触发更新
  await fetchPost()  // fetchPost 内部会调用 recordView
})

// 组件卸载时清理，防止内存泄漏并恢复页面标题
onUnmounted(() => {
  window.removeEventListener('scroll', updateReadingProgress)
  document.removeEventListener('click', handleContentClick)
  document.removeEventListener('keydown', handleZoomKeydown)
  document.body.style.overflow = ''
  if (contentRef.value) {
    cleanupCopyButtons(contentRef.value)
  }
  cleanupScrollObserver()
  cleanupLazyImages()
  document.title = '手绘博客'
})
</script>

<style scoped>
.reading-progress {
  position: fixed;
  top: 0;
  left: 0;
  height: 3px;
  background: var(--accent-color);
  z-index: 200;
  transition: width 0.1s linear;
}

.article-page {
  position: relative;
  min-height: 100vh;
  padding: 36px 20px;
}

.article-container {
  position: relative;
  z-index: 1;
  max-width: 1200px;
  margin: 0 auto;
}

.article-layout {
  display: grid;
  grid-template-columns: 1fr 260px;
  gap: 32px;
}

.article-main {
  min-width: 0;
}

.article-sidebar {
  position: sticky;
  top: 100px;
  display: flex;
  flex-direction: column;
  gap: 16px;
  width: 260px;
  flex-shrink: 0;
  align-self: flex-start;
  max-height: calc(100vh - 140px);
  overflow-y: auto;
  /* 隐藏滚动条但保持滚动 */
  scrollbar-width: none;
  -ms-overflow-style: none;
}

.article-sidebar::-webkit-scrollbar {
  display: none;
}

.article-card {
  width: 100%;
}

:deep(.article-card:hover) {
  transform: none !important;
  box-shadow: none !important;
}

/* 响应式：小屏幕隐藏侧边栏 */
@media (max-width: 1024px) {
  .article-layout {
    grid-template-columns: 1fr;
  }

  .article-sidebar {
    display: none;
  }

  .article-container {
    max-width: 800px;
  }
}

.article-header {
  position: relative;
  text-align: center;
  padding-top: 16px;
}

.back-btn {
  position: absolute;
  left: 0;
  top: 16px;
}

.article-title {
  font-family: var(--font-display);
  font-size: 2.35rem;
  font-weight: 700;
  line-height: 1.3;
  color: var(--text-primary);
  margin: 16px 0;
  padding: 0 60px;
}

.article-meta {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  flex-wrap: wrap;
}

.article-date,
.article-views,
.article-reading-time {
  color: var(--text-secondary);
  font-size: 0.9rem;
}

.meta-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 10px;
  border: 1px dashed var(--border-subtle);
  border-radius: 999px;
  background: var(--bg-secondary);
  color: var(--text-secondary);
  font-size: 0.9rem;
  cursor: pointer;
  transition: color 0.2s, border-color 0.2s, transform 0.15s;
}

.meta-btn:hover:not(:disabled) {
  color: #e25563;
  border-color: #e25563;
}

.meta-btn:active:not(:disabled) {
  transform: scale(0.94);
}

.meta-btn.liked {
  color: #e25563;
  border-color: #e25563;
}

.meta-btn:disabled {
  opacity: 0.6;
  cursor: wait;
}

.mobile-toc {
  display: none;
  margin-top: 20px;
  padding: 12px 14px;
  background: var(--bg-secondary);
  border: 1px dashed var(--border-subtle);
  border-radius: 8px;
}

.mobile-toc-summary {
  cursor: pointer;
  font-weight: 600;
  color: var(--text-primary);
}

.mobile-toc-list {
  list-style: none;
  margin: 10px 0 0;
  padding: 0;
}

.mobile-toc-item {
  padding: 5px 0;
  color: var(--text-secondary);
  cursor: pointer;
  font-size: 0.92rem;
}

.mobile-toc-item:hover {
  color: var(--accent-secondary);
}

.mobile-toc-item.level-2 {
  padding-left: 14px;
}

.mobile-toc-item.level-3 {
  padding-left: 28px;
  font-size: 0.86rem;
}

@media (max-width: 1024px) {
  .mobile-toc {
    display: block;
  }
}

.article-content {
  padding: 24px 4px 12px;
  line-height: 1.85;
  color: var(--text-primary);
  font-size: 1.05rem;
  word-break: break-word;
}

.article-content :deep(p) {
  margin: 0 0 16px;
}

.article-content :deep(h1),
.article-content :deep(h2),
.article-content :deep(h3) {
  margin: 28px 0 12px;
  font-family: var(--font-display);
  line-height: 1.35;
  color: var(--text-primary);
}

.article-content :deep(hr) {
  border: none;
  border-top: 1.5px dashed var(--border-subtle);
  margin: 24px 0;
}

.article-content :deep(pre) {
  background: var(--code-bg);
  border: 1px solid var(--border-subtle);
  padding: 16px;
  border-radius: 8px;
  overflow-x: auto;
  margin: 18px 0;
}

.article-content :deep(code) {
  background: var(--code-bg);
  padding: 2px 6px;
  border-radius: 4px;
  font-family: var(--font-mono);
  font-size: 0.88em;
}

.article-content :deep(pre code) {
  background: none;
  padding: 0;
}

.article-content :deep(blockquote) {
  margin: 16px 0;
  padding: 10px 16px;
  border-left: 4px solid var(--accent-color);
  background: var(--blockquote-bg);
  border-radius: 0 6px 6px 0;
  color: var(--text-secondary);
}

.article-content :deep(ul),
.article-content :deep(ol) {
  margin: 12px 0 16px;
  padding-left: 24px;
}

.article-content :deep(li) {
  margin-bottom: 6px;
}

.article-content :deep(del) {
  color: var(--text-secondary);
}

.article-content :deep(a) {
  color: var(--accent-secondary);
  text-underline-offset: 3px;
}

.article-content :deep(img) {
  display: block;
  max-width: 100%;
  margin: 18px auto;
  border-radius: 8px;
  border: 1px solid var(--border-subtle);
  opacity: 0;
  transition: opacity 0.3s ease-in;
}

.article-content :deep(img[src]) {
  opacity: 1;
}

.article-content :deep(pre) {
  position: relative;
  padding-right: 40px;
}

.article-content :deep(pre .copy-btn) {
  position: absolute;
  top: 8px;
  right: 8px;
  width: 28px;
  height: 28px;
  border: none;
  background: rgba(0, 0, 0, 0.05);
  border-radius: 4px;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--text-secondary);
  transition: all 0.2s;
}

.article-content :deep(pre .copy-btn:hover) {
  background: rgba(0, 0, 0, 0.1);
  color: var(--text-primary);
}

.article-content :deep(pre .copy-btn.copied) {
  color: #27ae60;
}

.not-found {
  display: flex;
  justify-content: center;
}

.adjacent-nav {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
  margin-top: 20px;
}

.adjacent-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 14px 16px;
  background: var(--card-bg);
  border: 1.5px dashed var(--border-color);
  border-radius: 8px;
  cursor: pointer;
  transition: transform 0.2s ease, border-color 0.2s ease;
}

.adjacent-item:hover {
  transform: translateY(-2px);
  border-style: solid;
}

.adjacent-item.next {
  text-align: right;
}

.adjacent-label {
  font-size: 0.85rem;
  color: var(--text-secondary);
}

.adjacent-title {
  font-family: var(--font-display);
  font-size: 1.15rem;
  font-weight: 700;
  color: var(--text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

@media (max-width: 640px) {
  .adjacent-nav {
    grid-template-columns: 1fr;
  }

  .adjacent-item.next {
    text-align: left;
  }
}

.skeleton-container {
  max-width: 800px;
  margin: 0 auto;
}

.skeleton-content {
  padding: 20px 0;
}

.skeleton-title {
  margin: 0 auto 20px;
}

.skeleton-meta {
  display: flex;
  justify-content: center;
  gap: 16px;
  margin-bottom: 32px;
}

.skeleton-body {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

/* ========== 移动端响应式样式 ========== */
@media (max-width: 768px) {
  .article-page {
    padding: 20px 16px;
  }

  .article-title {
    font-size: 1.8rem;
    padding: 0 40px;
  }

  .article-content {
    padding: 16px 0;
    font-size: 1rem;
  }

  .back-btn {
    position: static;
    margin-bottom: 12px;
  }

  .article-header {
    padding-top: 8px;
  }

  .article-meta {
    gap: 8px;
    font-size: 0.85rem;
  }

  .article-content :deep(pre) {
    padding: 12px;
  }

  .article-content :deep(img) {
    border-radius: 6px;
  }
}

/* ========== 图片放大预览 ========== */
.image-zoom {
  position: fixed;
  inset: 0;
  z-index: 2000;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  background: rgba(18, 22, 31, 0.85);
  cursor: zoom-out;
}

.image-zoom img {
  max-width: 100%;
  max-height: 100%;
  object-fit: contain;
  border-radius: 4px;
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.4);
}

.image-zoom-close {
  position: absolute;
  top: 16px;
  right: 16px;
  width: 40px;
  height: 40px;
  font-size: 1.5rem;
  line-height: 1;
  color: #fff;
  background: rgba(255, 255, 255, 0.15);
  border: none;
  border-radius: 50%;
  cursor: pointer;
}

.image-zoom-close:hover {
  background: rgba(255, 255, 255, 0.3);
}

.article-content :deep(img) {
  cursor: zoom-in;
}

/* ========== 版权声明 ========== */
.post-copyright {
  margin-top: 20px;
  padding: 16px 20px;
  font-size: 0.85rem;
  line-height: 1.8;
  color: var(--text-secondary);
  background: var(--bg-secondary, rgba(0, 0, 0, 0.02));
  border: 1.5px solid var(--border-color, rgba(0, 0, 0, 0.12));
  border-radius: 6px;
  transform: rotate(-0.15deg);
}

.post-copyright p {
  margin: 0;
}

.post-copyright a {
  color: var(--accent-color, #ff6b6b);
  word-break: break-all;
}

.copyright-note {
  opacity: 0.75;
}

/* ========== 超小屏幕 ========== */
@media (max-width: 480px) {
  .article-title {
    font-size: 1.5rem;
    padding: 0 30px;
  }

  .article-content {
    font-size: 0.95rem;
    line-height: 1.7;
  }
}
</style>
