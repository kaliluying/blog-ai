<!--
  AdminPostNew.vue - 新建/编辑文章页面组件

  本组件提供后台新建和编辑文章功能，包括：
  1. 文章标题、摘要、标签编辑
  2. Markdown 内容编辑（支持实时预览）
  3. 表单验证和提交
  4. 支持编辑模式加载已有文章数据
-->

<template>
  <!-- 页面容器 -->
  <div class="admin-new-page">
    <!-- 手绘风格背景 -->
    <HandDrawnBackground />

    <!-- 管理页面容器 -->
    <div class="admin-container">
      <HandDrawnCard class="admin-card">

        <!-- 页面头部 -->
        <div class="page-header">
          <!-- 返回按钮 -->
          <n-button quaternary @click="handleBack">
            ← 返回
          </n-button>
          <h1 class="page-title">{{ isEditMode ? '编辑文章' : '新建文章' }}</h1>
        </div>

        <!-- 加载状态 -->
        <div v-if="loading" class="loading-state">
          <n-spin size="large" />
          <p>加载中...</p>
        </div>

        <!-- 分隔线 -->
        <HandDrawnDivider />

        <!-- 表单区域 -->
        <div v-if="!loading" class="form-container">
          <!-- 本地自动草稿恢复提示 -->
          <div v-if="pendingLocalDraft" class="local-draft-banner">
            <span>检测到上次未提交的本地草稿（{{ formatDraftTime(pendingLocalDraft.savedAt) }}）</span>
            <div class="draft-banner-actions">
              <n-button size="tiny" type="primary" @click="restoreLocalDraft">恢复草稿</n-button>
              <n-button size="tiny" quaternary @click="discardLocalDraft">忽略</n-button>
            </div>
          </div>

          <!-- 标题输入 -->
          <div class="form-row">
            <span class="form-label">标题</span>
            <n-input v-model:value="formData.title" placeholder="请输入文章标题" size="large"
              :status="titleValidation.exists ? 'error' : undefined" />
            <!-- 标题验证提示 -->
            <div v-if="titleValidation.checking" class="title-validation checking">
              <n-spin size="small" /> 正在检查标题...
            </div>
            <div v-else-if="titleValidation.exists" class="title-validation error">
              ⚠️ {{ titleValidation.message }}
            </div>
            <div v-else-if="titleValidation.message && !titleValidation.checking" class="title-validation success">
              ✓ {{ titleValidation.message }}
            </div>
          </div>

          <!-- 摘要输入 -->
          <div class="form-row">
            <span class="form-label">摘要</span>
            <n-input v-model:value="formData.excerpt" type="textarea" placeholder="请输入文章摘要" :rows="2" />
          </div>

          <!-- 标签输入 -->
          <div class="form-row">
            <span class="form-label">标签</span>
            <n-dynamic-tags v-model:value="formData.tags" />
          </div>

          <!-- 定时发布 -->
          <div class="form-row">
            <span class="form-label">定时发布</span>
            <div class="publish-date-row">
              <n-switch v-model:value="enableSchedule" />
              <span class="schedule-hint">{{ enableSchedule ? '设置发布时间' : '立即发布' }}</span>
            </div>
            <n-date-picker
              v-if="enableSchedule"
              v-model:value="publishDateValue"
              type="datetime"
              clearable
              style="width: 300px"
              placeholder="选择发布时间"
              value-format="yyyy-MM-dd'T'HH:mm"
            />
          </div>

          <!-- 内容编辑/预览/分栏 -->
          <div class="form-row">
            <div class="editor-header-row">
              <span class="form-label">内容</span>
              <span v-if="lastAutoSavedText" class="autosave-hint">{{ lastAutoSavedText }}</span>
            </div>
            <div class="editor-container">
              <!-- 编辑器标签页 -->
              <div class="editor-tabs">
                <n-button :type="editorMode === 'edit' ? 'primary' : 'default'" @click="editorMode = 'edit'"
                  size="small">
                  编辑
                </n-button>
                <n-button :type="editorMode === 'preview' ? 'primary' : 'default'" @click="editorMode = 'preview'"
                  size="small">
                  预览
                </n-button>
                <n-button :type="editorMode === 'split' ? 'primary' : 'default'" @click="editorMode = 'split'"
                  size="small" class="split-tab-btn">
                  分栏预览
                </n-button>
                <input
                  ref="fileInputRef"
                  type="file"
                  accept="image/jpeg,image/png,image/gif,image/webp"
                  class="hidden-file-input"
                  @change="handleImagePick"
                />
                <n-button
                  size="small"
                  class="upload-btn"
                  :loading="uploadingImage"
                  :disabled="editorMode === 'preview'"
                  @click="fileInputRef?.click()"
                >
                  插入图片
                </n-button>
              </div>

              <div
                ref="editorBodyRef"
                :class="['editor-body', `mode-${editorMode}`, { dragging: isDragging }]"
                @paste="handlePaste"
                @dragenter.prevent="onDragEnter"
                @dragleave="onDragLeave"
                @dragover.prevent
                @drop.prevent="handleDrop"
              >
                <div v-if="isDragging" class="drop-hint" aria-hidden="true">松开上传图片</div>
                <!-- 编辑框 -->
                <n-input
                  v-if="editorMode === 'edit' || editorMode === 'split'"
                  v-model:value="formData.content"
                  type="textarea"
                  placeholder="支持 Markdown / GFM 表格 / 任务列表 / 代码高亮&#10;&#10;**粗体** *斜体* ~~删除线~~&#10;# 一级标题&#10;- [x] 任务项&#10;| 列1 | 列2 |&#10;```python&#10;print('hello')&#10;```"
                  :rows="18"
                  class="markdown-editor"
                />

                <!-- 预览区域 -->
                <div
                  v-if="editorMode === 'preview' || editorMode === 'split'"
                  class="markdown-preview markdown-body"
                  v-html="renderedContent"
                ></div>
              </div>
            </div>
          </div>

          <!-- 表单操作按钮 -->
          <div class="form-actions">
            <n-button @click="handleBack">取消</n-button>
            <n-button :loading="submitting" @click="handleSubmit('draft')">
              保存为草稿
            </n-button>
            <n-button type="primary" :loading="submitting" @click="handleSubmit('published')">
              {{ isEditMode ? (currentStatus === 'draft' ? '发布文章' : '保存修改') : '发布文章' }}
            </n-button>
          </div>
        </div>

      </HandDrawnCard>
    </div>
  </div>
</template>

<script setup lang="ts">
// 从 vue 导入 Composition API 工具
import { ref, computed, onMounted, watch, nextTick } from 'vue'

// 从 VueUse 导入防抖函数
import { useDebounceFn } from '@vueuse/core'

// 从 vue-router 导入路由功能
import { useRouter, useRoute } from 'vue-router'

// 从 naive-ui 导入消息提示和对话框
import {
  useMessage,
  NButton,
  NInput,
  NDynamicTags,
  NSwitch,
  NDatePicker,
  NSpin
} from 'naive-ui'

// 导入自定义手绘风格组件
import HandDrawnCard from '@/components/HandDrawnCard.vue'
import HandDrawnDivider from '@/components/HandDrawnDivider.vue'
import HandDrawnBackground from '@/components/HandDrawnBackground.vue'

// 导入 API 和工具函数
import { blogApi, adminApi } from '@/api'
import type { BlogPostCreate } from '@/types'
import { renderMarkdownSafe } from '@/utils/markdown'
import { navigateBack } from '@/utils/navigation'

// 导入 stores
import { useAuthStore } from '@/stores/auth'
import { useBlogStore } from '@/stores/blog'

// ========== 类型定义 ==========

type FormData = BlogPostCreate

type SubmitData = BlogPostCreate & {
  publish_date?: string
}

// ========== 组合式函数 ==========

// 路由实例
const router = useRouter()

const handleBack = () => navigateBack(router, '/admin/posts')

// 路由参数（用于判断是否为编辑模式）
const route = useRoute()

// 消息提示实例
const message = useMessage()

// 认证状态
const authStore = useAuthStore()
const blogStore = useBlogStore()

// ========== 辅助函数 ==========

const redirectToLogin = () => {
  router.replace({ name: 'AdminLogin', query: { redirect: route.fullPath } })
}

// ========== 响应式状态 ==========

// 是否为编辑模式
const isEditMode = computed(() => !!route.params.id)

// 文章 ID（编辑模式时使用）
const postId = computed(() => {
  const id = Number(route.params.id)
  return isNaN(id) ? null : id
})

// 加载状态
const loading = ref(false)

// 提交状态（控制按钮 loading）
const submitting = ref(false)

// 编辑器模式：'edit' | 'preview' | 'split'
const editorMode = ref<'edit' | 'preview' | 'split'>('split')

// 图片上传
const fileInputRef = ref<HTMLInputElement | null>(null)
const editorBodyRef = ref<HTMLElement | null>(null)
const uploadingImage = ref(false)

/** 在光标处插入 Markdown（光标不可用时追加到末尾） */
const insertAtCursor = (text: string) => {
  const textarea = editorBodyRef.value?.querySelector('textarea')
  const content = formData.value.content
  if (!textarea) {
    formData.value.content = `${content}\n${text}\n`
    return
  }
  const start = textarea.selectionStart ?? content.length
  const end = textarea.selectionEnd ?? start
  formData.value.content = content.slice(0, start) + text + content.slice(end)
  nextTick(() => {
    textarea.focus()
    const pos = start + text.length
    textarea.setSelectionRange(pos, pos)
  })
}

const handleImagePick = (event: Event) => {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (file) uploadAndInsert(file)
}

const uploadAndInsert = async (file: File) => {
  if (!/^image\/(jpeg|png|gif|webp)$/.test(file.type)) {
    message.error('仅支持 jpg/png/gif/webp 图片')
    return
  }
  if (file.size > 5 * 1024 * 1024) {
    message.error('图片不能超过 5MB')
    return
  }
  uploadingImage.value = true
  try {
    const url = await adminApi.uploadImage(file)
    // 粘贴/拖入的图往往叫 image.png，用「图片」当 alt 更有意义
    const alt = /^image(\.|$)/.test(file.name) ? '图片' : file.name.replace(/\.[^.]+$/, '')
    insertAtCursor(`![${alt}](${url})`)
    message.success('图片已上传')
  } catch {
    message.error('图片上传失败')
  } finally {
    uploadingImage.value = false
  }
}

const handlePaste = (event: ClipboardEvent) => {
  const item = Array.from(event.clipboardData?.items || []).find(
    (i) => i.kind === 'file' && i.type.startsWith('image/')
  )
  const file = item?.getAsFile()
  if (!file) return
  event.preventDefault()
  uploadAndInsert(file)
}

const handleDrop = (event: DragEvent) => {
  dragDepth.value = 0
  const file = Array.from(event.dataTransfer?.files || []).find((f) =>
    f.type.startsWith('image/')
  )
  if (!file) return
  uploadAndInsert(file)
}

// 用计数器避免掠过子元素时 dragleave 误销高亮
const dragDepth = ref(0)
const isDragging = computed(() => dragDepth.value > 0)

const onDragEnter = (event: DragEvent) => {
  if (!event.dataTransfer?.types?.includes('Files')) return
  dragDepth.value += 1
}

const onDragLeave = () => {
  if (dragDepth.value > 0) dragDepth.value -= 1
}
const currentStatus = ref<'draft' | 'published'>('published')

interface LocalDraftPayload {
  title: string
  excerpt: string
  content: string
  tags: string[]
  savedAt: number
}

const pendingLocalDraft = ref<LocalDraftPayload | null>(null)
const lastAutoSavedText = ref('')
const draftStorageKey = computed(() =>
  isEditMode.value && postId.value !== null
    ? `blog_local_draft_post_${postId.value}`
    : 'blog_local_draft_new'
)

const formatDraftTime = (ts: number) => {
  const d = new Date(ts)
  return `${d.getHours().toString().padStart(2, '0')}:${d.getMinutes().toString().padStart(2, '0')}`
}

const saveLocalDraft = useDebounceFn(() => {
  if (!formData.value.title && !formData.value.excerpt && !formData.value.content) return
  try {
    const payload: LocalDraftPayload = {
      title: formData.value.title,
      excerpt: formData.value.excerpt,
      content: formData.value.content,
      tags: [...(formData.value.tags || [])],
      savedAt: Date.now()
    }
    localStorage.setItem(draftStorageKey.value, JSON.stringify(payload))
    lastAutoSavedText.value = `本地草稿已自动保存于 ${formatDraftTime(payload.savedAt)}`
  } catch {
    // 忽略存储配额限制
  }
}, 800)

const checkLocalDraft = () => {
  try {
    const raw = localStorage.getItem(draftStorageKey.value)
    if (!raw) return
    const parsed = JSON.parse(raw) as LocalDraftPayload
    if (parsed && (parsed.title || parsed.content || parsed.excerpt)) {
      pendingLocalDraft.value = parsed
    }
  } catch {
    localStorage.removeItem(draftStorageKey.value)
  }
}

const restoreLocalDraft = () => {
  if (!pendingLocalDraft.value) return
  formData.value.title = pendingLocalDraft.value.title || ''
  formData.value.excerpt = pendingLocalDraft.value.excerpt || ''
  formData.value.content = pendingLocalDraft.value.content || ''
  formData.value.tags = pendingLocalDraft.value.tags || []
  pendingLocalDraft.value = null
  message.success('已恢复本地草稿')
}

const discardLocalDraft = () => {
  pendingLocalDraft.value = null
  localStorage.removeItem(draftStorageKey.value)
}

// 表单数据
const formData = ref<FormData>({
  title: '',
  excerpt: '',
  content: '',
  tags: [],
  publish_date: undefined
})

// 是否启用定时发布
const enableSchedule = ref(false)

// 定时发布时间（时间戳，用于 date-picker 绑定）
const publishDateValue = ref<number | null>(null)

// 标题验证状态
const titleValidation = ref<{
  checking: boolean
  exists: boolean
  message: string
}>({
  checking: false,
  exists: false,
  message: ''
})

// ========== 计算属性 ==========

/**
 * 渲染后的内容（计算属性）
 * 使用共享的 Markdown 渲染函数并消毒 HTML
 * 当 formData.content 变化时自动重新渲染
 */
const renderedContent = computed(() => {
  if (!formData.value.content) return '<p class="empty-hint">预览区域</p>'
  return renderMarkdownSafe(formData.value.content)
})

/**
 * 获取文章数据（编辑模式使用）
 * 从后端 API 获取单篇文章的数据并填充表单
 */
const fetchPost = async () => {
  // 验证是否为有效的编辑模式
  if (!isEditMode.value || postId.value === null) return

  loading.value = true
  try {
    const post = await blogApi.getPost(postId.value)
    currentStatus.value = post.status === 'draft' ? 'draft' : 'published'
    formData.value = {
      title: post.title,
      excerpt: post.excerpt,
      content: post.content,
      tags: post.tags || [],
      publish_date: undefined
    }
    // 如果文章是定时发布的（未来时间），显示定时发布设置
    if (post.is_scheduled && post.date) {
      enableSchedule.value = true
      // 转换为时间戳
      publishDateValue.value = new Date(post.date).getTime()
    }
    // 重置标题验证状态
    titleValidation.value = {
      checking: false,
      exists: false,
      message: ''
    }
  } catch (e) {
    message.error('获取文章失败')
    console.error(e)
    router.push('/admin/posts')
  } finally {
    loading.value = false
  }
}

/**
 * 检查标题是否重复
 * 使用防抖避免频繁请求
 */
const checkTitleDuplicate = async () => {
  const title = formData.value.title.trim()

  // 如果标题为空，重置验证状态
  if (!title) {
    titleValidation.value = {
      checking: false,
      exists: false,
      message: ''
    }
    return
  }

  // 设置检查中状态
  titleValidation.value.checking = true

  // 未登录时跳过标题检查
  const token = localStorage.getItem('adminToken')
  if (!token) {
    titleValidation.value = {
      checking: false,
      exists: false,
      message: ''
    }
    return
  }

  try {
    const data = await blogApi.checkTitle({
      title,
      excludeId: postId.value || undefined
    })
    titleValidation.value = {
      checking: false,
      exists: data.exists,
      message: data.message
    }
  } catch (error: unknown) {
    const axiosError = error as { response?: { status?: number } }
    if (axiosError.response?.status === 401) {
      localStorage.removeItem('adminToken')
      authStore.token = null
      redirectToLogin()
    }
    titleValidation.value = {
      checking: false,
      exists: false,
      message: ''
    }
  }
}

/**
 * 处理表单提交
 * 验证表单数据并调用 API 创建或更新文章
 */
const handleSubmit = async (targetStatus: 'draft' | 'published' = 'published') => {
  // 检查标题是否存在
  if (titleValidation.value.exists) {
    message.warning('标题已存在，请使用其他标题')
    return
  }

  // 表单验证
  if (!formData.value.title || !formData.value.excerpt || !formData.value.content) {
    message.warning('请填写完整信息')
    return
  }

  // 编辑模式下的 ID 验证
  if (isEditMode.value && postId.value === null) {
    message.error('无效的文章 ID')
    return
  }

  // 如果启用了定时发布但没有设置时间
  if (targetStatus === 'published' && enableSchedule.value && publishDateValue.value === null) {
    message.warning('请设置定时发布时间')
    return
  }

  // 开始提交
  submitting.value = true

  try {
    const submitData: SubmitData = {
      title: formData.value.title,
      excerpt: formData.value.excerpt,
      content: formData.value.content,
      tags: formData.value.tags,
      status: targetStatus
    }

    if (enableSchedule.value && publishDateValue.value !== null) {
      const date = new Date(publishDateValue.value)
      submitData.publish_date = date.toISOString().slice(0, 16)
    }

    if (isEditMode.value) {
      await blogApi.updatePost(postId.value!, submitData)
      message.success(targetStatus === 'draft' ? '已保存为草稿' : '文章更新成功')
    } else {
      await blogApi.createPost(submitData)
      message.success(targetStatus === 'draft' ? '草稿已保存' : '文章发布成功')
    }
    localStorage.removeItem(draftStorageKey.value)
    blogStore.invalidateCache()
    router.push('/admin/posts')
  } catch (e) {
    message.error(isEditMode.value ? '更新失败' : '发布失败')
    console.error(e)
  } finally {
    submitting.value = false
  }
}

// ========== 监听器 ==========

/**
 * 防抖后的标题检查函数（500ms 延迟）
 */
const debouncedCheckTitle = useDebounceFn(() => {
  checkTitleDuplicate()
}, 500)

/**
 * 监听标题变化，使用防抖检查重复
 */
watch(() => formData.value.title, () => {
  debouncedCheckTitle()
})

watch(
  () => [formData.value.title, formData.value.excerpt, formData.value.content, formData.value.tags],
  () => {
    if (!loading.value) {
      saveLocalDraft()
    }
  },
  { deep: true }
)

// ========== 生命周期 ==========

// 组件挂载时检查登录状态
onMounted(async () => {
  // 初始化 auth store
  if (!authStore.initialized) {
    await authStore.init()
  }

  // 未登录时显示登录对话框
  if (!authStore.isLoggedIn) {
    redirectToLogin()
  } else {
    if (window.innerWidth < 900) {
      editorMode.value = 'edit'
    }
    await fetchPost()
    checkLocalDraft()
  }
})
</script>

<style scoped>
.admin-new-page {
  position: relative;
  min-height: 100vh;
  padding: 40px 20px;
}

.admin-container {
  position: relative;
  z-index: 1;
  max-width: 1180px;
  margin: 0 auto;
}

.admin-card {
  width: 100%;
}

.loading-state {
  text-align: center;
  padding: 60px 20px;
  color: #7f8c8d;
}

.loading-state p {
  margin-top: 16px;
}

.page-header {
  display: flex;
  align-items: center;
  gap: 20px;
}

.page-title {
  font-family: 'Caveat', cursive;
  font-size: 2rem;
  color: #2c3e50;
  margin: 0;
}

.form-container {
  padding: 20px 0;
}

.form-row {
  margin-bottom: 24px;
}

.form-label {
  display: block;
  font-weight: 500;
  color: #34495e;
  margin-bottom: 8px;
}

.publish-date-row {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 8px;
}

.schedule-hint {
  font-size: 0.875rem;
  color: #7f8c8d;
}

.local-draft-banner {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  padding: 10px 14px;
  margin-bottom: 18px;
  background: var(--bg-secondary);
  border: 1.5px dashed var(--accent-color);
  border-radius: 8px;
  color: var(--text-primary);
  font-size: 0.9rem;
}

.draft-banner-actions {
  display: flex;
  gap: 8px;
  flex-shrink: 0;
}

.editor-header-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.autosave-hint {
  font-size: 0.8rem;
  color: var(--text-secondary);
}

.editor-container {
  border: 1.5px solid var(--border-subtle);
  border-radius: 8px;
  overflow: hidden;
  background: var(--card-bg);
}

.editor-tabs {
  display: flex;
  gap: 6px;
  padding: 8px;
  background: var(--bg-secondary);
  border-bottom: 1px solid var(--border-subtle);
}

.hidden-file-input {
  display: none;
}

.upload-btn {
  margin-left: auto;
}

.editor-body.mode-split {
  display: grid;
  grid-template-columns: 1fr 1fr;
}

.editor-body {
  position: relative;
}

.drop-hint {
  position: absolute;
  inset: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  border: 2px dashed var(--accent-color, #ff6b6b);
  border-radius: 8px;
  background: var(--bg-overlay, rgba(255, 107, 107, 0.08));
  color: var(--accent-color, #ff6b6b);
  font-size: 0.95rem;
  pointer-events: none;
  z-index: 5;
}

.editor-body.mode-split .markdown-preview {
  border-left: 1px solid var(--border-subtle);
  min-height: 430px;
  max-height: 560px;
}

@media (max-width: 860px) {
  .split-tab-btn {
    display: none;
  }

  .editor-body.mode-split {
    grid-template-columns: 1fr;
  }
}

.markdown-editor {
  :deep(textarea) {
    border: none !important;
    border-radius: 0 !important;
    font-family: var(--font-mono);
    font-size: 14px;
    line-height: 1.65;
    resize: vertical;
  }
}

.markdown-preview {
  padding: 20px;
  min-height: 350px;
  max-height: 500px;
  overflow-y: auto;
  background: var(--card-bg);
  color: var(--text-primary);
  line-height: 1.8;
}

.markdown-preview :deep(h1),
.markdown-preview :deep(h2),
.markdown-preview :deep(h3) {
  margin: 16px 0 8px;
  color: var(--text-primary);
}

.markdown-preview :deep(p) {
  margin: 8px 0;
}

.markdown-preview :deep(pre) {
  background: var(--code-bg);
  padding: 12px;
  border-radius: 6px;
  overflow-x: auto;
}

.markdown-preview :deep(code) {
  background: var(--code-bg);
  padding: 2px 6px;
  border-radius: 3px;
  font-family: var(--font-mono);
  font-size: 0.9em;
}

.markdown-preview :deep(pre code) {
  background: none;
  padding: 0;
}

.markdown-preview :deep(blockquote) {
  margin: 8px 0;
  padding: 8px 16px;
  border-left: 4px solid var(--accent-color);
  background: var(--blockquote-bg);
  color: var(--text-secondary);
}

.markdown-preview :deep(li) {
  margin-left: 20px;
}

.markdown-preview :deep(del) {
  color: var(--text-secondary);
}

.markdown-preview :deep(a) {
  color: var(--accent-secondary);
}

.empty-hint {
  color: #999;
  font-style: italic;
}

.form-actions {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  margin-top: 32px;
  padding-top: 24px;
  border-top: 1px solid #eee;
}

.title-validation {
  margin-top: 8px;
  font-size: 0.875rem;
  display: flex;
  align-items: center;
  gap: 6px;

  &.checking {
    color: #7f8c8d;
  }

  &.error {
    color: #e74c3c;
  }

  &.success {
    color: #27ae60;
  }
}
</style>
