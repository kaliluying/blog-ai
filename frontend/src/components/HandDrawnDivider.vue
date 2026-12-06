<!--
  HandDrawnDivider.vue - 手绘风格分隔线组件

  使用 Rough.js 绘制双线交叉手绘分隔线，支持暗黑模式与容器尺寸变化重绘。
-->

<template>
  <div ref="dividerRef" class="hand-drawn-divider" aria-hidden="true"></div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted, watch } from 'vue'
import rough from 'roughjs'
import { useThemeStore } from '@/stores/theme'

const dividerRef = ref<HTMLElement | null>(null)
const themeStore = useThemeStore()
let resizeObserver: ResizeObserver | null = null

const getStrokeColor = (isPrimary: boolean) => {
  if (themeStore.isDark) {
    return isPrimary ? '#64748b' : '#94a3b8'
  }
  return isPrimary ? '#2c3a47' : '#64748b'
}

const drawDivider = () => {
  if (!dividerRef.value) return

  const element = dividerRef.value
  element.querySelectorAll('svg').forEach((svg) => svg.remove())

  const width = element.offsetWidth || 200
  const svgNS = 'http://www.w3.org/2000/svg'
  const svg = document.createElementNS(svgNS, 'svg')
  svg.setAttribute('width', `${width}`)
  svg.setAttribute('height', '14')
  svg.style.display = 'block'

  const generator = rough.svg(svg)

  const line1 = generator.line(0, 7, width, 7, {
    stroke: getStrokeColor(true),
    strokeWidth: 1.5,
    roughness: 1.2,
    bowing: 0.4,
    seed: 17
  })

  const line2 = generator.line(8, 9, Math.max(16, width - 16), 5, {
    stroke: getStrokeColor(false),
    strokeWidth: 0.9,
    roughness: 1.5,
    bowing: 0.8,
    seed: 29
  })

  svg.appendChild(line1)
  svg.appendChild(line2)
  element.appendChild(svg)
}

onMounted(() => {
  drawDivider()
  resizeObserver = new ResizeObserver(drawDivider)
  if (dividerRef.value) {
    resizeObserver.observe(dividerRef.value)
  }
})

onUnmounted(() => {
  resizeObserver?.disconnect()
})

watch(() => themeStore.isDark, drawDivider)
</script>

<style scoped>
.hand-drawn-divider {
  width: 100%;
  height: 14px;
  opacity: 0.75;
}
</style>
