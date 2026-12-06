<!--
  AdminSettings.vue - 管理后台设置页面

  管理站点公开配置（标题、副标题、公告、博主信息、评论总开关、每页数量）与评论限流设置。
-->

<template>
  <div class="admin-settings">
    <div class="settings-header">
      <h1 class="settings-title">站点设置</h1>
      <p class="settings-subtitle">管理博客的外观文案、评论策略与系统配置</p>
    </div>

    <!-- 站点信息与博主资料 -->
    <div class="settings-section">
      <HandDrawnCard class="settings-card">
        <h3 class="section-title">站点与博主资料</h3>
        <p class="section-desc">修改后将即时驱动前台导航、首页介绍、公告与关于页面</p>

        <div class="form-grid">
          <div class="form-field">
            <label class="setting-label">博客标题</label>
            <n-input v-model:value="siteForm.site_title" placeholder="手绘博客" />
          </div>
          <div class="form-field">
            <label class="setting-label">首页副标题</label>
            <n-input v-model:value="siteForm.site_subtitle" placeholder="记录想法，分享技术，热爱生活" />
          </div>
          <div class="form-field">
            <label class="setting-label">博主昵称</label>
            <n-input v-model:value="siteForm.author_name" placeholder="博主大大" />
          </div>
          <div class="form-field">
            <label class="setting-label">个人简介</label>
            <n-input v-model:value="siteForm.author_bio" placeholder="热爱编程，专注于AI全栈开发" />
          </div>
          <div class="form-field">
            <label class="setting-label">GitHub 链接</label>
            <n-input v-model:value="siteForm.github_url" placeholder="https://github.com/..." />
          </div>
          <div class="form-field">
            <label class="setting-label">联系邮箱</label>
            <n-input v-model:value="siteForm.author_email" placeholder="name@example.com" />
          </div>
          <div class="form-field full-width">
            <label class="setting-label">侧边栏公告</label>
            <n-input
              v-model:value="siteForm.site_notice"
              type="textarea"
              :rows="2"
              placeholder="输入侧边栏公告内容"
            />
          </div>
        </div>

        <div class="section-actions">
          <n-button type="primary" :loading="savingSite" @click="saveSiteSettings">
            保存站点信息
          </n-button>
        </div>
      </HandDrawnCard>
    </div>

    <!-- 阅读与评论设置 -->
    <div class="settings-section">
      <HandDrawnCard class="settings-card">
        <h3 class="section-title">阅读与评论控制</h3>
        <p class="section-desc">控制首页分页密度与匿名评论行为</p>

        <div class="setting-item">
          <div class="setting-info">
            <div class="setting-label">开启全站评论</div>
            <div class="setting-desc">关闭后前台不再显示评论表单，后端同时拒绝新增评论</div>
          </div>
          <div class="setting-control">
            <n-switch v-model:value="commentEnabled" />
          </div>
        </div>

        <div class="setting-item">
          <div class="setting-info">
            <div class="setting-label">首页每页文章数</div>
            <div class="setting-desc">默认每次分页加载的文章数量（1 - 50）</div>
          </div>
          <div class="setting-control">
            <n-input-number v-model:value="postsPerPage" :min="1" :max="50" style="width: 120px" />
          </div>
        </div>

        <div class="setting-item">
          <div class="setting-info">
            <div class="setting-label">评论频率限制</div>
            <div class="setting-desc">
              每 {{ commentRateWindow }} 秒内最多可发送 {{ commentRateLimit }} 条评论
            </div>
          </div>
          <div class="setting-control">
            <n-space>
              <n-input-number v-model:value="commentRateWindow" :min="10" :max="3600" style="width: 120px">
                <template #suffix>秒</template>
              </n-input-number>
              <span class="divider">/</span>
              <n-input-number v-model:value="commentRateLimit" :min="1" :max="100" style="width: 120px">
                <template #suffix>条</template>
              </n-input-number>
              <n-button type="primary" @click="saveCommentAndReadingSettings" :loading="saving">
                保存策略
              </n-button>
            </n-space>
          </div>
        </div>
      </HandDrawnCard>
    </div>

    <!-- 系统信息 -->
    <div class="settings-section">
      <HandDrawnCard class="settings-card">
        <h3 class="section-title">系统安全状态</h3>
        <p class="section-desc">当前运行时安全策略</p>

        <div class="setting-item">
          <div class="setting-info">
            <div class="setting-label">JWT 令牌过期时间</div>
            <div class="setting-desc">管理员登录令牌的有效期</div>
          </div>
          <div class="setting-control">
            <n-tag type="info">{{ jwtExpireMinutes / 60 }} 小时</n-tag>
          </div>
        </div>

        <div class="setting-item">
          <div class="setting-info">
            <div class="setting-label">登录防爆破保护</div>
            <div class="setting-desc">15 分钟内同一 IP 连续输错 10 次密码将被临时拦截</div>
          </div>
          <div class="setting-control">
            <n-tag type="success">已启用</n-tag>
          </div>
        </div>
      </HandDrawnCard>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useMessage, NInput, NInputNumber, NButton, NSpace, NTag, NSwitch } from 'naive-ui'
import HandDrawnCard from '@/components/HandDrawnCard.vue'
import { settingsApi } from '@/api'
import { useAdminStore } from '@/stores/auth'
import { useSiteSettingsStore } from '@/stores/settings'
import { useBlogStore } from '@/stores/blog'

const router = useRouter()
const route = useRoute()
const adminStore = useAdminStore()
const siteSettingsStore = useSiteSettingsStore()
const blogStore = useBlogStore()
const message = useMessage()

const saving = ref(false)
const savingSite = ref(false)

const commentRateLimit = ref(5)
const commentRateWindow = ref(60)
const jwtExpireMinutes = ref(1440)
const commentEnabled = ref(true)
const postsPerPage = ref(10)

const siteForm = reactive({
  site_title: '手绘博客',
  site_subtitle: '记录想法，分享技术，热爱生活',
  site_notice: '欢迎来到我的手绘博客！这里记录了我的学习笔记和生活感悟。如果有任何问题，欢迎留言交流。',
  author_name: '博主大大',
  author_bio: '热爱编程，专注于AI全栈开发',
  github_url: 'https://github.com/kaliluying',
  author_email: 'kaliluying@gmail.com'
})

const loadSettings = async () => {
  try {
    const [adminRes, publicRes] = await Promise.all([
      settingsApi.getSettings(),
      siteSettingsStore.fetchPublicSettings(true)
    ])

    siteForm.site_title = publicRes.site_title
    siteForm.site_subtitle = publicRes.site_subtitle
    siteForm.site_notice = publicRes.site_notice
    siteForm.author_name = publicRes.author_name
    siteForm.author_bio = publicRes.author_bio
    siteForm.github_url = publicRes.github_url
    siteForm.author_email = publicRes.author_email
    commentEnabled.value = publicRes.comment_enabled !== 'false'
    postsPerPage.value = parseInt(publicRes.posts_per_page) || 10

    for (const setting of adminRes.settings) {
      switch (setting.key) {
        case 'comment_rate_limit':
          commentRateLimit.value = parseInt(setting.value) || 5
          break
        case 'comment_rate_window':
          commentRateWindow.value = parseInt(setting.value) || 60
          break
        case 'jwt_expire_minutes':
          jwtExpireMinutes.value = parseInt(setting.value) || 1440
          break
      }
    }
  } catch (error) {
    console.error('加载设置失败:', error)
    message.error('加载设置失败')
  }
}

const saveSiteSettings = async () => {
  savingSite.value = true
  try {
    const entries: Array<[string, string]> = [
      ['site_title', siteForm.site_title.trim() || '手绘博客'],
      ['site_subtitle', siteForm.site_subtitle.trim()],
      ['site_description', siteForm.site_subtitle.trim()],
      ['site_notice', siteForm.site_notice.trim()],
      ['author_name', siteForm.author_name.trim() || '博主大大'],
      ['author_bio', siteForm.author_bio.trim()],
      ['github_url', siteForm.github_url.trim()],
      ['author_email', siteForm.author_email.trim()]
    ]
    await Promise.all(entries.map(([key, value]) => settingsApi.updateSetting(key, value)))
    siteSettingsStore.invalidate()
    await siteSettingsStore.fetchPublicSettings(true)
    message.success('站点信息已保存')
  } catch (error) {
    console.error('保存站点信息失败:', error)
    message.error('保存站点信息失败')
  } finally {
    savingSite.value = false
  }
}

const saveCommentAndReadingSettings = async () => {
  saving.value = true
  try {
    await Promise.all([
      settingsApi.updateSetting('comment_enabled', commentEnabled.value ? 'true' : 'false'),
      settingsApi.updateSetting('posts_per_page', String(postsPerPage.value)),
      settingsApi.updateSetting('comment_rate_limit', String(commentRateLimit.value)),
      settingsApi.updateSetting('comment_rate_window', String(commentRateWindow.value))
    ])
    siteSettingsStore.invalidate()
    await siteSettingsStore.fetchPublicSettings(true)
    blogStore.invalidateCache()
    message.success('阅读与评论策略已保存')
  } catch (error) {
    console.error('保存设置失败:', error)
    message.error('保存设置失败')
  } finally {
    saving.value = false
  }
}

onMounted(async () => {
  if (!adminStore.initialized) {
    await adminStore.init()
  }

  if (!adminStore.isLoggedIn) {
    router.replace({ name: 'AdminLogin', query: { redirect: route.fullPath } })
    return
  }

  loadSettings()
})
</script>

<style scoped>
.admin-settings {
  max-width: 860px;
  margin: 0 auto;
  padding: 24px;
}

.settings-header {
  margin-bottom: 28px;
}

.settings-title {
  font-family: var(--font-display);
  font-size: 2rem;
  font-weight: 700;
  color: var(--text-primary);
  margin: 0 0 8px;
}

.settings-subtitle {
  color: var(--text-secondary);
  margin: 0;
}

.settings-section {
  margin-bottom: 24px;
}

.settings-card {
  width: 100%;
}

.section-title {
  font-family: var(--font-display);
  font-size: 1.4rem;
  font-weight: 700;
  color: var(--text-primary);
  margin: 0 0 6px;
}

.section-desc {
  color: var(--text-secondary);
  font-size: 14px;
  margin: 0 0 20px;
}

.form-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}

.form-field.full-width {
  grid-column: 1 / -1;
}

.section-actions {
  margin-top: 20px;
  display: flex;
  justify-content: flex-end;
}

.setting-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
  padding: 16px 0;
  border-bottom: 1px dashed var(--border-subtle);
}

.setting-item:last-child {
  border-bottom: none;
}

.setting-label {
  display: block;
  font-weight: 600;
  color: var(--text-primary);
  margin-bottom: 6px;
}

.setting-desc {
  color: var(--text-secondary);
  font-size: 13px;
}

.setting-control {
  display: flex;
  align-items: center;
  gap: 12px;
}

.divider {
  color: var(--text-secondary);
}

@media (max-width: 720px) {
  .form-grid {
    grid-template-columns: 1fr;
  }

  .setting-item {
    flex-direction: column;
    align-items: flex-start;
  }
}
</style>
