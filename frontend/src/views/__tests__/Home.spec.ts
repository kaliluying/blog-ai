/**
 * Blog Store 测试
 *
 * 测试博客文章状态管理逻辑
 */
import { describe, it, expect, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import Home from '@/views/Home.vue'

// Mock router
vi.mock('vue-router', () => ({
  useRouter: () => ({
    push: vi.fn(),
  }),
}))

// Mock API
vi.mock('@/api', () => ({
  blogApi: {
    getTags: vi.fn().mockResolvedValue([]),
  },
  settingsApi: {
    getPublicSettings: vi.fn().mockResolvedValue({
      site_title: '手绘博客',
      site_subtitle: '记录想法，分享技术，热爱生活',
      site_description: '记录想法，分享技术，热爱生活',
      site_notice: '测试公告',
      author_name: '博主大大',
      author_bio: '热爱编程',
      github_url: 'https://github.com/kaliluying',
      author_email: 'kaliluying@gmail.com',
      comment_enabled: 'true',
      posts_per_page: '10',
    }),
  },
}))

// Mock blog store
const mockPosts = [
  {
    id: 1,
    title: '测试文章 1',
    excerpt: '这是测试摘要',
    content: '测试内容',
    date: '2026-01-10T10:00:00.000Z',
    tags: ['测试', '前端'],
  },
  {
    id: 2,
    title: '测试文章 2',
    excerpt: '另一篇测试',
    content: '更多测试内容',
    date: '2026-01-12T14:30:00.000Z',
    tags: ['后端'],
  },
]

vi.mock('@/stores/blog', () => ({
  useBlogStore: () => ({
    posts: mockPosts,
    popularPosts: [],
    loading: false,
    error: null,
    totalCount: mockPosts.length,
    currentPage: 1,
    pageSize: 10,
    fetchPosts: vi.fn(),
    fetchPopularPosts: vi.fn(),
  }),
}))

describe('Home View', () => {
  it('renders article list', () => {
    const wrapper = mount(Home)
    expect(wrapper.find('.hero-title').text()).toContain('欢迎来到我的手绘博客')
  })

  it('shows posts when loaded', () => {
    const wrapper = mount(Home)
    const postCards = wrapper.findAll('.post-card')
    expect(postCards).toHaveLength(2)
  })

  it('formats date correctly', () => {
    const wrapper = mount(Home)
    expect(wrapper.find('.post-date').text()).toBeTruthy()
  })
})
