/**
 * Blog Store - 博客文章状态管理
 *
 * 使用 Pinia 管理文章列表、热门文章、标签与详情缓存，
 * 避免重复网络请求并在鼠标悬停时支持预加载。
 */

import { defineStore } from 'pinia'
import { ref } from 'vue'
import { blogApi, viewApi } from '@/api'
import type { BlogPost, ViewCountResponse } from '@/types'

const LIST_CACHE_TTL_MS = 30_000
const DETAIL_CACHE_TTL_MS = 60_000

export const useBlogStore = defineStore('blog', () => {
  const posts = ref<BlogPost[]>([])
  const loading = ref(false)
  const error = ref<string | null>(null)
  const originalError = ref<Error | null>(null)
  const popularPosts = ref<BlogPost[]>([])
  const tags = ref<Array<{ name: string; count: number }>>([])
  const totalCount = ref(0)
  const currentPage = ref(1)
  const pageSize = ref(10)

  // 客户端内存缓存
  const pageCache = new Map<string, { posts: BlogPost[]; total: number; ts: number }>()
  const postDetailCache = new Map<number, { post: BlogPost; ts: number }>()
  const inflightPostRequests = new Map<number, Promise<BlogPost>>()
  let popularFetchedAt = 0
  let tagsFetchedAt = 0

  const normalizePosts = (value: unknown): BlogPost[] => {
    if (Array.isArray(value)) {
      return value as BlogPost[]
    }

    if (value && typeof value === 'object') {
      const candidate = value as { items?: unknown; posts?: unknown }
      if (Array.isArray(candidate.items)) {
        return candidate.items as BlogPost[]
      }
      if (Array.isArray(candidate.posts)) {
        return candidate.posts as BlogPost[]
      }
    }

    return []
  }

  const setLoading = (isLoading: boolean) => {
    loading.value = isLoading
  }

  const setError = (err: string, original?: Error) => {
    error.value = err
    originalError.value =
      original instanceof Error ? original : original ? new Error(String(original)) : null
    console.error(original)
  }

  const resetError = () => {
    error.value = null
    originalError.value = null
  }

  const invalidateCache = () => {
    pageCache.clear()
    postDetailCache.clear()
    popularFetchedAt = 0
    tagsFetchedAt = 0
  }

  const fetchPosts = async (page: number = 1, size: number = 10, force: boolean = false) => {
    resetError()
    currentPage.value = page
    pageSize.value = size

    const cacheKey = `${page}:${size}`
    const cached = pageCache.get(cacheKey)
    if (!force && cached && Date.now() - cached.ts < LIST_CACHE_TTL_MS) {
      posts.value = cached.posts
      totalCount.value = cached.total
      return
    }

    setLoading(true)
    const skip = (page - 1) * size

    try {
      const [postsData, countData] = await Promise.all([
        blogApi.getPosts(skip, size),
        blogApi.getPostCount(),
      ])
      const normalized = normalizePosts(postsData)
      const count = typeof countData === 'number' ? countData : 0
      posts.value = normalized
      totalCount.value = count
      pageCache.set(cacheKey, { posts: normalized, total: count, ts: Date.now() })
    } catch (e) {
      setError('获取文章列表失败', e instanceof Error ? e : new Error(String(e)))
    } finally {
      setLoading(false)
    }
  }

  const fetchAllPosts = async (includeScheduled: boolean = false) => {
    setLoading(true)
    resetError()

    try {
      posts.value = normalizePosts(await blogApi.getPosts(0, 1000, includeScheduled))
    } catch (e) {
      setError('获取文章列表失败', e instanceof Error ? e : new Error(String(e)))
    } finally {
      setLoading(false)
    }
  }

  const fetchAdminPosts = async () => {
    await fetchAllPosts(true)
  }

  const getPostById = (id: number) => {
    return posts.value.find((post: BlogPost) => post.id === id)
  }

  const getCachedPost = (id: number): BlogPost | null => {
    const cached = postDetailCache.get(id)
    if (cached && cached.post.content && Date.now() - cached.ts < DETAIL_CACHE_TTL_MS) {
      return cached.post
    }
    return null
  }

  const loadPostDetail = async (id: number, force: boolean = false): Promise<BlogPost> => {
    if (!force) {
      const cached = getCachedPost(id)
      if (cached) return cached
    }

    const existing = inflightPostRequests.get(id)
    if (existing) return existing

    const req = blogApi
      .getPost(id)
      .then((post) => {
        postDetailCache.set(id, { post, ts: Date.now() })
        return post
      })
      .finally(() => {
        inflightPostRequests.delete(id)
      })

    inflightPostRequests.set(id, req)
    return req
  }

  const prefetchPost = (id: number) => {
    if (getCachedPost(id) || inflightPostRequests.has(id)) return
    void loadPostDetail(id).catch(() => {})
  }

  const fetchPostById = async (id: number, force: boolean = false): Promise<BlogPost | null> => {
    const cached = !force ? getCachedPost(id) : null
    if (cached) return cached

    setLoading(true)
    resetError()

    try {
      const post = await loadPostDetail(id, force)
      if (!posts.value.find((p: BlogPost) => p.id === id)) {
        posts.value.push(post)
      }
      return post
    } catch (e) {
      setError('获取文章失败', e instanceof Error ? e : new Error(String(e)))
      return null
    } finally {
      setLoading(false)
    }
  }

  const fetchPopularPosts = async (limit: number = 5, force: boolean = false) => {
    if (
      !force &&
      popularPosts.value.length > 0 &&
      Date.now() - popularFetchedAt < LIST_CACHE_TTL_MS
    ) {
      return
    }
    try {
      popularPosts.value = normalizePosts(await viewApi.getPopularPosts(limit))
      popularFetchedAt = Date.now()
    } catch (e) {
      console.error('获取热门文章失败', e)
    }
  }

  const fetchTags = async (force: boolean = false): Promise<Array<{ name: string; count: number }>> => {
    if (!force && tags.value.length > 0 && Date.now() - tagsFetchedAt < DETAIL_CACHE_TTL_MS) {
      return tags.value
    }
    try {
      const result = await blogApi.getTags()
      if (Array.isArray(result)) {
        tags.value = result
        tagsFetchedAt = Date.now()
      }
    } catch {
      // 回退由调用方处理
    }
    return tags.value
  }

  const recordAndGetViewCount = async (postId: number): Promise<number> => {
    try {
      const result: ViewCountResponse = await viewApi.recordView(postId)
      const post = posts.value.find((p: BlogPost) => p.id === postId)
      if (post) {
        post.view_count = result.view_count
      }
      const cached = postDetailCache.get(postId)
      if (cached) {
        cached.post.view_count = result.view_count
      }
      return result.view_count
    } catch (e) {
      console.error('获取阅读量失败', e)
      return 0
    }
  }

  return {
    posts,
    loading,
    error,
    originalError,
    popularPosts,
    tags,
    totalCount,
    currentPage,
    pageSize,
    fetchPosts,
    fetchAllPosts,
    fetchAdminPosts,
    getPostById,
    getCachedPost,
    loadPostDetail,
    prefetchPost,
    fetchPostById,
    fetchPopularPosts,
    fetchTags,
    recordAndGetViewCount,
    invalidateCache,
  }
})
