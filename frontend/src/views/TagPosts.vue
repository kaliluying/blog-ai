<!--
  TagPosts.vue - 标签文章列表页面组件

  本组件用于展示指定标签下的所有文章
-->
<template>
  <div class="tag-posts-page">
    <HandDrawnBackground />

    <div class="posts-container">
      <HandDrawnCard class="posts-card" :hover-effect="false">
        <div class="tag-header">
          <n-button quaternary @click="handleBack">
            ← 返回
          </n-button>
          <div class="tag-title-wrapper">
            <n-tag size="large" round type="info">
              标签：{{ tag }}
            </n-tag>
            <p class="tag-count">共 {{ posts.length }} 篇文章</p>
          </div>
        </div>

        <div v-if="loading" class="loading-state">
          <n-spin size="large" />
          <p>加载中...</p>
        </div>

        <div v-else-if="posts.length === 0" class="empty-state">
          <p>暂无该标签的文章</p>
        </div>

        <div v-else class="posts-list">
          <HandDrawnCard
            v-for="post in posts"
            :key="post.id"
            :title="post.title"
            class="post-card"
            clickable
            :aria-label="`阅读文章: ${post.title}`"
            @click="readMore(post.id)"
          >
            <div class="post-meta">
              <n-tag v-for="t in (post.tags || [])" :key="t" size="small" round>
                {{ t }}
              </n-tag>
              <span class="post-date">{{ formatDate(post.date) }}</span>
            </div>
            <p class="post-excerpt">{{ post.excerpt }}</p>
            <n-button quaternary @click.stop="readMore(post.id)">
              阅读更多 →
            </n-button>
          </HandDrawnCard>
        </div>
      </HandDrawnCard>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { NSpin, NButton, NTag } from 'naive-ui'
import HandDrawnCard from '@/components/HandDrawnCard.vue'
import HandDrawnBackground from '@/components/HandDrawnBackground.vue'
import { blogApi } from '@/api'
import type { BlogPost } from '@/types'
import { formatDate } from '@/utils/date'
import { navigateBack } from '@/utils/navigation'

const router = useRouter()
const route = useRoute()

const handleBack = () => navigateBack(router, '/')

const loading = ref(false)
const posts = ref<BlogPost[]>([])

const tag = computed(() => route.params.tag as string)

const fetchTaggedPosts = async () => {
  if (!tag.value) {
    posts.value = []
    return
  }
  loading.value = true
  try {
    posts.value = await blogApi.getPosts(0, 100, false, tag.value)
  } catch (e) {
    console.error('获取标签文章失败:', e)
    posts.value = []
  } finally {
    loading.value = false
  }
}

const readMore = (id: number) => {
  router.push(`/article/${id}`)
}

onMounted(() => {
  fetchTaggedPosts()
})

watch(() => route.params.tag, () => {
  fetchTaggedPosts()
})
</script>

<style scoped>
.tag-posts-page {
  position: relative;
  min-height: 100vh;
  padding: 40px 20px;
}

.posts-container {
  position: relative;
  z-index: 1;
  max-width: 800px;
  margin: 0 auto;
}

.posts-card {
  width: 100%;
}

.tag-header {
  display: flex;
  align-items: flex-start;
  gap: 16px;
  margin-bottom: 24px;
}

.tag-title-wrapper {
  flex: 1;
  text-align: center;
}

.tag-title-wrapper .n-tag {
  font-size: 1.1rem;
}

.tag-count {
  color: var(--text-secondary);
  margin: 8px 0 0 0;
  font-size: 0.9rem;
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

.posts-list {
  display: flex;
  flex-direction: column;
  gap: 24px;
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

.post-excerpt {
  color: var(--text-primary);
  line-height: 1.6;
  margin-bottom: 16px;
}
</style>
