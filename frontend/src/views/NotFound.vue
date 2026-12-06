<template>
  <div class="not-found-page">
    <HandDrawnBackground />
    <div class="not-found-container">
      <HandDrawnCard class="not-found-card" :hover-effect="false">
        <div class="not-found-inner">
          <HandDrawnIcon type="star" :size="48" />
          <h1 class="code-404">404</h1>
          <h2 class="title-404">这页纸好像被风吹走了</h2>
          <p class="desc-404">你访问的页面不存在或已被移动，可以回到首页继续浏览。</p>
          <div class="actions-404">
            <n-button type="primary" @click="router.push('/')">返回首页</n-button>
            <n-button @click="router.push('/archive')">查看归档</n-button>
          </div>
        </div>
      </HandDrawnCard>
    </div>
  </div>
</template>

<script setup lang="ts">
import { useRouter } from 'vue-router'
import HandDrawnBackground from '@/components/HandDrawnBackground.vue'
import HandDrawnCard from '@/components/HandDrawnCard.vue'
import HandDrawnIcon from '@/components/HandDrawnIcon.vue'

defineOptions({ name: 'NotFoundPage' })

const router = useRouter()
</script>

<style scoped>
.not-found-page {
  position: relative;
  min-height: calc(100vh - 130px);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 40px 20px;
}

.not-found-container {
  position: relative;
  z-index: 1;
  max-width: 520px;
  width: 100%;
}

.not-found-inner {
  text-align: center;
  padding: 20px 8px;
}

.code-404 {
  font-family: var(--font-display);
  font-size: 4.5rem;
  line-height: 1;
  margin: 12px 0 8px;
  color: var(--accent-color);
}

.title-404 {
  font-family: var(--font-display);
  font-size: 1.75rem;
  margin: 0 0 12px;
  color: var(--text-primary);
}

.desc-404 {
  color: var(--text-secondary);
  margin: 0 0 24px;
  line-height: 1.6;
}

.actions-404 {
  display: flex;
  justify-content: center;
  gap: 12px;
}
</style>
