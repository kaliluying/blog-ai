<template>
  <div class="search-page">
    <div class="container">
      <div class="page-header">
        <n-button quaternary @click="handleBack">
          ← 返回
        </n-button>
        <h1 class="page-title">
          搜索结果: "{{ searchQuery }}"
        </h1>
      </div>

      <div class="inline-search-bar">
        <n-input
          v-model:value="inputKeyword"
          placeholder="输入关键词回车搜索..."
          clearable
          @keyup.enter="submitNewSearch"
        />
        <n-button type="primary" @click="submitNewSearch">搜索</n-button>
      </div>

      <n-spin :show="loading">
        <div v-if="results.length > 0" class="results">
          <div v-for="post in results" :key="post.id" class="result-item">
            <router-link :to="'/article/' + post.id" class="result-title">
              <span v-html="highlightText(post.title)"></span>
            </router-link>
            <p class="result-excerpt" v-html="highlightText(post.excerpt)"></p>
            <div class="result-meta">
              <n-tag v-for="tag in (post.tags || [])" :key="tag" size="small">
                {{ tag }}
              </n-tag>
              <span class="result-date">{{ formatShortDate(post.date) }}</span>
            </div>
          </div>
        </div>

        <div v-else-if="!loading" class="no-results">
          <n-empty description="未找到相关文章">
            <template #extra>
              <p>试试其他关键词吧~</p>
              <router-link to="/">
                <n-button type="primary">返回首页</n-button>
              </router-link>
            </template>
          </n-empty>
        </div>
      </n-spin>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NButton, NEmpty, NInput, NSpin, NTag } from 'naive-ui'
import { blogApi } from '@/api'
import type { BlogPost } from '@/types'
import { formatShortDate } from '@/utils/date'
import { navigateBack } from '@/utils/navigation'

defineOptions({
  name: 'SearchPage'
})

const route = useRoute()
const router = useRouter()
const handleBack = () => navigateBack(router, '/')
const searchQuery = ref('')
const inputKeyword = ref('')
const results = ref<BlogPost[]>([])
const loading = ref(false)

const escapeHtml = (str: string) =>
  str
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')

const escapeRegExp = (str: string) => str.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

const highlightText = (raw: string): string => {
  const safe = escapeHtml(raw || '')
  const kw = searchQuery.value.trim()
  if (!kw) return safe
  const re = new RegExp(`(${escapeRegExp(escapeHtml(kw))})`, 'gi')
  return safe.replace(re, '<mark class="search-highlight">$1</mark>')
}

const submitNewSearch = () => {
  const q = inputKeyword.value.trim()
  if (q) {
    router.push({ path: '/search', query: { q } })
  }
}

const performSearch = async () => {
  const query = (route.query.q as string) || ''
  searchQuery.value = query
  inputKeyword.value = query
  if (!query.trim()) {
    results.value = []
    return
  }

  loading.value = true
  try {
    results.value = await blogApi.searchPosts(query.trim())
  } catch (error) {
    console.error('搜索失败:', error)
    results.value = []
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  performSearch()
})

watch(() => route.query.q, () => {
  performSearch()
})
</script>

<style scoped>
.search-page {
  padding: 40px 20px;
  min-height: calc(100vh - 140px);
}

.container {
  max-width: 800px;
  margin: 0 auto;
}

.page-header {
  display: flex;
  align-items: center;
  gap: 16px;
  margin-bottom: 20px;
}

.inline-search-bar {
  display: flex;
  gap: 10px;
  margin-bottom: 24px;
}

.page-title {
  font-family: var(--font-display);
  font-size: 1.9rem;
  color: var(--text-primary);
  margin: 0;
  flex: 1;
  text-align: center;
  padding-right: 80px;
}

.results {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.result-item {
  background: var(--card-bg);
  padding: 22px;
  border: 2px solid var(--border-color);
  border-radius: 8px 8px 4px 4px;
  transition: transform 0.2s, box-shadow 0.2s, background-color 0.25s;
}

.result-item:hover {
  transform: translate(-2px, -2px);
  box-shadow: 4px 4px 0 var(--border-color);
}

.result-title {
  font-size: 1.35rem;
  font-weight: 700;
  color: var(--text-primary);
  text-decoration: none;
  display: block;
  margin-bottom: 10px;
  font-family: var(--font-display);
}

.result-title:hover {
  color: var(--accent-color);
}

.result-excerpt {
  color: var(--text-secondary);
  line-height: 1.6;
  margin-bottom: 12px;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.result-meta {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.result-date {
  color: var(--text-secondary);
  font-size: 0.9rem;
  margin-left: auto;
}

.no-results {
  text-align: center;
  padding: 60px 20px;
}

:deep(.search-highlight) {
  background: rgba(194, 89, 63, 0.2);
  color: var(--accent-color);
  padding: 0 3px;
  border-radius: 3px;
}
</style>
