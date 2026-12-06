/**
 * 公开站点配置 Store
 */

import { defineStore } from 'pinia'
import { ref } from 'vue'
import { settingsApi } from '@/api'
import type { PublicSettings } from '@/types'

const DEFAULT_PUBLIC_SETTINGS: PublicSettings = {
  site_title: '手绘博客',
  site_subtitle: '记录想法，分享技术，热爱生活',
  site_description: '记录想法，分享技术，热爱生活',
  site_notice: '欢迎来到我的手绘博客！这里记录了我的学习笔记和生活感悟。如果有任何问题，欢迎留言交流。',
  author_name: '博主大大',
  author_bio: '热爱编程，专注于AI全栈开发',
  github_url: 'https://github.com/kaliluying',
  author_email: 'kaliluying@gmail.com',
  comment_enabled: 'true',
  posts_per_page: '10',
}

export const useSiteSettingsStore = defineStore('siteSettings', () => {
  const settings = ref<PublicSettings>({ ...DEFAULT_PUBLIC_SETTINGS })
  const loaded = ref(false)
  let inflight: Promise<PublicSettings> | null = null

  const fetchPublicSettings = async (force: boolean = false): Promise<PublicSettings> => {
    if (loaded.value && !force) {
      return settings.value
    }
    if (inflight && !force) {
      return inflight
    }
    inflight = settingsApi
      .getPublicSettings()
      .then((res) => {
        if (res && typeof res === 'object') {
          settings.value = { ...DEFAULT_PUBLIC_SETTINGS, ...res }
          loaded.value = true
        }
        return settings.value
      })
      .catch(() => settings.value)
      .finally(() => {
        inflight = null
      })

    return inflight
  }

  const invalidate = () => {
    loaded.value = false
  }

  return {
    settings,
    loaded,
    fetchPublicSettings,
    invalidate,
  }
})
