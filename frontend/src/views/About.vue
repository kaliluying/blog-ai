<!--
  About.vue - 关于页面组件

  展示博主个人信息、技能标签与真实可用的联系方式（联动公开站点配置）。
-->

<template>
  <div class="about-page">
    <HandDrawnBackground />

    <div class="about-container">
      <HandDrawnCard title="关于我" class="about-card">
        <div class="about-content">
          <div class="about-avatar">
            <HandDrawnIcon type="heart" :size="80" />
          </div>

          <h3 class="about-author">{{ settings.author_name }}</h3>
          <p class="about-intro">
            {{ settings.author_bio }}
          </p>

          <p>
            这个博客是我记录学习心得、分享全栈开发实践和生活随笔的地方，
            喜欢简洁流畅的交互，也喜欢手绘纸张般的温度。
          </p>

          <h4>技能标签</h4>
          <div class="skills-list">
            <n-tag v-for="skill in skills" :key="skill" round size="medium">
              {{ skill }}
            </n-tag>
          </div>

          <h4>联系我</h4>
          <div class="contact-links">
            <a
              v-if="settings.github_url"
              :href="settings.github_url"
              target="_blank"
              rel="noopener noreferrer"
              class="contact-anchor"
            >
              <n-button quaternary>
                <HandDrawnIcon type="comment" :size="20" />
                <span class="contact-label">GitHub</span>
              </n-button>
            </a>
            <a
              v-if="settings.author_email"
              :href="`mailto:${settings.author_email}`"
              class="contact-anchor"
            >
              <n-button quaternary>
                <HandDrawnIcon type="bookmark" :size="20" />
                <span class="contact-label">邮箱</span>
              </n-button>
            </a>
          </div>
        </div>
      </HandDrawnCard>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted } from 'vue'
import HandDrawnCard from '@/components/HandDrawnCard.vue'
import HandDrawnIcon from '@/components/HandDrawnIcon.vue'
import HandDrawnBackground from '@/components/HandDrawnBackground.vue'
import { useSiteSettingsStore } from '@/stores/settings'

defineOptions({
  name: 'AboutPage'
})

const siteSettingsStore = useSiteSettingsStore()
const settings = computed(() => siteSettingsStore.settings)
const skills = ['Vue 3', 'TypeScript', 'Python', 'FastAPI', 'PostgreSQL', 'UI Design']

onMounted(() => {
  void siteSettingsStore.fetchPublicSettings()
})
</script>

<style scoped>
.about-page {
  position: relative;
  min-height: 100vh;
  padding: 40px 20px;
}

.about-container {
  position: relative;
  z-index: 1;
  max-width: 700px;
  margin: 0 auto;
}

.about-card {
  width: 100%;
}

.about-content {
  text-align: center;
}

.about-avatar {
  display: inline-flex;
  justify-content: center;
  margin-bottom: 14px;
}

.about-author {
  font-family: var(--font-display);
  font-size: 1.7rem;
  margin: 0 0 10px;
  color: var(--text-primary);
}

.about-intro {
  font-size: 1.08rem;
  font-weight: 600;
  color: var(--text-primary);
  margin-bottom: 14px;
}

.about-content p {
  line-height: 1.8;
  color: var(--text-secondary);
  margin-bottom: 16px;
}

.about-content h4 {
  font-family: var(--font-display);
  font-size: 1.35rem;
  color: var(--text-primary);
  margin: 24px 0 12px;
}

.skills-list {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 8px;
}

.contact-links {
  display: flex;
  justify-content: center;
  gap: 16px;
}

.contact-anchor {
  text-decoration: none;
}

.contact-label {
  margin-left: 6px;
}
</style>
