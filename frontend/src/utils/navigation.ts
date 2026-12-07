import type { Router } from 'vue-router'

interface VueRouterHistoryState {
  back?: string | null
}

/**
 * 安全返回上一页：
 * 当存在应用内历史记录（history.state.back 非空）时调用 router.back()；
 * 当用户通过外部链接或新标签页直接进入当前页时，跳转到指定兜底路径（默认首页 '/'），
 * 避免点击返回按钮无反应或意外跳出站点。
 */
export const navigateBack = (router: Router, fallbackPath = '/'): void => {
  const routerHistoryState = router.options?.history?.state as VueRouterHistoryState | undefined
  const windowHistoryState =
    typeof window !== 'undefined'
      ? (window.history.state as VueRouterHistoryState | null)
      : null

  const backTarget = routerHistoryState?.back ?? windowHistoryState?.back
  if (backTarget) {
    router.back()
    return
  }

  void router.push(fallbackPath)
}
