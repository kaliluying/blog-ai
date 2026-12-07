import { describe, it, expect, vi, beforeEach } from 'vitest'
import type { Router } from 'vue-router'
import { navigateBack } from '@/utils/navigation'

const createMockRouter = (backState: string | null | undefined) => {
  const back = vi.fn()
  const push = vi.fn().mockResolvedValue(undefined)
  const router = {
    back,
    push,
    options: {
      history: {
        state: backState === undefined ? undefined : { back: backState },
      },
    },
  } as unknown as Router

  return { router, back, push }
}

describe('navigateBack', () => {
  beforeEach(() => {
    window.history.replaceState(null, '', '/')
  })

  it('pushes fallback path when opened directly without in-app history', () => {
    const { router, back, push } = createMockRouter(null)

    navigateBack(router)

    expect(back).not.toHaveBeenCalled()
    expect(push).toHaveBeenCalledWith('/')
  })

  it('pushes custom fallback path when provided and no back state exists', () => {
    const { router, back, push } = createMockRouter(undefined)

    navigateBack(router, '/admin/posts')

    expect(back).not.toHaveBeenCalled()
    expect(push).toHaveBeenCalledWith('/admin/posts')
  })

  it('calls router.back() when in-app back state exists on router history', () => {
    const { router, back, push } = createMockRouter('/archive')

    navigateBack(router)

    expect(back).toHaveBeenCalledTimes(1)
    expect(push).not.toHaveBeenCalled()
  })

  it('falls back to window.history.state.back when router history state has no back', () => {
    window.history.replaceState({ back: '/tag/AI' }, '', '/article/1')
    const { router, back, push } = createMockRouter(null)

    navigateBack(router)

    expect(back).toHaveBeenCalledTimes(1)
    expect(push).not.toHaveBeenCalled()
  })
})
