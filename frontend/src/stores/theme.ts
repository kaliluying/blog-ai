/**
 * Theme Store - 主题状态管理
 *
 * 支持浅色（light）、深色（dark）与跟随系统（system）三种模式，
 * 并监听系统配色变化实时同步。
 */

import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

export type ThemeMode = 'light' | 'dark' | 'system'

export const useThemeStore = defineStore('theme', () => {
  const theme = ref<ThemeMode>('light')
  const systemDark = ref(false)
  let mediaQuery: MediaQueryList | null = null
  let mediaListener: ((e: MediaQueryListEvent) => void) | null = null

  const isDark = computed(() =>
    theme.value === 'dark' || (theme.value === 'system' && systemDark.value)
  )

  const updateTheme = () => {
    const resolved = isDark.value ? 'dark' : 'light'
    document.documentElement.setAttribute('data-theme', resolved)
    if (isDark.value) {
      document.documentElement.classList.add('dark')
      document.documentElement.style.backgroundColor = '#12161f'
    } else {
      document.documentElement.classList.remove('dark')
      document.documentElement.style.backgroundColor = '#fbf9f4'
    }
  }

  const init = () => {
    if (typeof window !== 'undefined' && window.matchMedia) {
      mediaQuery = window.matchMedia('(prefers-color-scheme: dark)')
      systemDark.value = mediaQuery.matches
      if (!mediaListener) {
        mediaListener = (e: MediaQueryListEvent) => {
          systemDark.value = e.matches
          if (theme.value === 'system') {
            updateTheme()
          }
        }
        mediaQuery.addEventListener?.('change', mediaListener)
      }
    }

    const saved = localStorage.getItem('themeMode') as ThemeMode | null
    if (saved === 'light' || saved === 'dark' || saved === 'system') {
      theme.value = saved
    }

    updateTheme()
  }

  const setTheme = (newTheme: ThemeMode) => {
    theme.value = newTheme
    localStorage.setItem('themeMode', newTheme)
    updateTheme()
  }

  const toggleTheme = () => {
    if (theme.value === 'light') {
      setTheme('dark')
    } else if (theme.value === 'dark') {
      setTheme('system')
    } else {
      setTheme('light')
    }
  }

  return {
    theme,
    isDark,
    init,
    setTheme,
    toggleTheme,
    updateTheme,
  }
})
