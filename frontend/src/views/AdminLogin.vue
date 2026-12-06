<!--
  AdminLogin.vue - 管理员登录页面

  采用与全站一致的手绘手账风格（HandDrawnCard + HandDrawnBackground + 亮/暗主题自适应）。
-->

<template>
  <div class="admin-login-page">
    <HandDrawnBackground />
    <PageDecorations />

    <div class="admin-login-container">
      <HandDrawnCard class="login-card" :hover-effect="false">
        <div class="login-header">
          <div class="login-emblem">
            <HandDrawnIcon type="bookmark" :size="40" />
          </div>
          <h1 class="login-title">博主验证</h1>
          <p class="login-subtitle">输入管理员密码以进入{{ siteTitle }}后台</p>
        </div>

        <HandDrawnDivider />

        <form class="login-form" @submit.prevent="handleLogin">
          <div class="form-group">
            <label for="admin-password" class="form-label">管理员密码</label>
            <n-input
              id="admin-password"
              v-model:value="password"
              type="password"
              show-password-on="click"
              size="large"
              placeholder="请输入管理员密码"
              :disabled="loading"
              :input-props="{ autocomplete: 'current-password' }"
              @keyup.enter="handleLogin"
            />
          </div>

          <p v-if="error" class="error-message" role="alert">
            {{ error }}
          </p>

          <n-button
            type="primary"
            size="large"
            block
            attr-type="submit"
            :loading="loading"
            class="login-button"
          >
            {{ loading ? '验证中...' : '进入后台' }}
          </n-button>
        </form>

        <div class="back-link">
          <router-link to="/">← 返回博客首页</router-link>
        </div>
      </HandDrawnCard>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useAdminStore } from '@/stores/auth'
import { useSiteSettingsStore } from '@/stores/settings'
import HandDrawnBackground from '@/components/HandDrawnBackground.vue'
import PageDecorations from '@/components/PageDecorations.vue'
import HandDrawnCard from '@/components/HandDrawnCard.vue'
import HandDrawnDivider from '@/components/HandDrawnDivider.vue'
import HandDrawnIcon from '@/components/HandDrawnIcon.vue'

defineOptions({ name: 'AdminLoginPage' })

const router = useRouter()
const route = useRoute()
const adminStore = useAdminStore()
const siteSettingsStore = useSiteSettingsStore()

const siteTitle = computed(() => siteSettingsStore.settings.site_title || '手绘博客')
const password = ref('')
const loading = ref(false)
const error = ref('')

const handleLogin = async () => {
  if (!password.value) {
    error.value = '请输入管理员密码'
    return
  }

  loading.value = true
  error.value = ''

  try {
    const success = await adminStore.login(password.value)

    if (success) {
      const redirect = route.query.redirect as string
      router.push(redirect || '/admin/posts')
    } else {
      error.value = adminStore.error || '密码错误'
    }
  } catch {
    error.value = '登录失败，请稍后重试'
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.admin-login-page {
  position: relative;
  min-height: calc(100vh - 130px);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 40px 20px;
}

.admin-login-container {
  position: relative;
  z-index: 1;
  width: 100%;
  max-width: 430px;
}

.login-card {
  width: 100%;
}

.login-header {
  text-align: center;
  padding: 4px 0 8px;
}

.login-emblem {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 64px;
  height: 64px;
  border-radius: 50%;
  background: var(--bg-secondary);
  border: 1.5px dashed var(--border-subtle);
  margin-bottom: 12px;
}

.login-title {
  margin: 0 0 6px;
  font-family: var(--font-display);
  font-size: 2rem;
  font-weight: 700;
  color: var(--text-primary);
}

.login-subtitle {
  margin: 0;
  color: var(--text-secondary);
  font-size: 0.94rem;
}

.login-form {
  display: flex;
  flex-direction: column;
  gap: 18px;
  margin-top: 16px;
}

.form-group {
  display: flex;
  flex-direction: column;
  gap: 8px;
  text-align: left;
}

.form-label {
  font-size: 0.92rem;
  color: var(--text-primary);
  font-weight: 600;
}

.error-message {
  color: var(--accent-color);
  font-size: 0.9rem;
  margin: 0;
  padding: 10px 12px;
  background: rgba(194, 89, 63, 0.1);
  border: 1px dashed var(--accent-color);
  border-radius: 6px;
  text-align: center;
}

.login-button {
  margin-top: 4px;
}

.back-link {
  margin-top: 20px;
  text-align: center;
  font-size: 0.92rem;
}

.back-link a {
  color: var(--text-secondary);
  text-decoration: none;
  transition: color 0.2s ease;
}

.back-link a:hover {
  color: var(--accent-color);
}
</style>
