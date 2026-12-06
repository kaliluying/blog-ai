<!--
  HandDrawnBackground.vue - 手绘风格背景点缀组件

  使用 Rough.js 在画布边缘绘制轻柔的素描装饰，支持亮/暗模式自动适配。
-->

<template>
  <div class="hand-drawn-background" ref="bgRef" aria-hidden="true"></div>
</template>

<script setup lang="ts">
import { ref, onMounted, watch } from 'vue'
import rough from 'roughjs'
import { useThemeStore } from '@/stores/theme'

const bgRef = ref<HTMLElement | null>(null)
const themeStore = useThemeStore()

// 固定比例坐标，避免重绘时随机跳动
const PRESET_ELEMENTS = [
  { type: 'circle', rx: 0.08, ry: 0.14, size: 22 },
  { type: 'circle', rx: 0.91, ry: 0.22, size: 18 },
  { type: 'circle', rx: 0.12, ry: 0.72, size: 26 },
  { type: 'circle', rx: 0.88, ry: 0.81, size: 20 },
  { type: 'line', rx: 0.06, ry: 0.36, size: 32 },
  { type: 'line', rx: 0.92, ry: 0.46, size: 28 },
  { type: 'line', rx: 0.14, ry: 0.88, size: 30 },
  { type: 'squiggle', rx: 0.86, ry: 0.12, size: 34 },
  { type: 'squiggle', rx: 0.07, ry: 0.56, size: 30 },
  { type: 'squiggle', rx: 0.89, ry: 0.65, size: 32 }
] as const

const drawBackground = () => {
  if (!bgRef.value) return

  const container = bgRef.value
  container.innerHTML = ''

  const width = container.offsetWidth || 1200
  const height = container.offsetHeight || 800
  const strokeColor = themeStore.isDark ? 'rgba(148, 163, 184, 0.14)' : 'rgba(44, 58, 71, 0.14)'

  const svgNS = 'http://www.w3.org/2000/svg'
  const svg = document.createElementNS(svgNS, 'svg')
  svg.setAttribute('width', '100%')
  svg.setAttribute('height', '100%')
  svg.style.position = 'absolute'
  svg.style.top = '0'
  svg.style.left = '0'
  svg.style.pointerEvents = 'none'

  const generator = rough.svg(svg)

  PRESET_ELEMENTS.forEach((item, index) => {
    const x = item.rx * width
    const y = item.ry * height
    const size = item.size
    const seed = 100 + index

    if (item.type === 'circle') {
      svg.appendChild(
        generator.circle(x, y, size, {
          stroke: strokeColor,
          strokeWidth: 1.1,
          fill: 'none',
          roughness: 1.8,
          seed
        })
      )
    } else if (item.type === 'line') {
      svg.appendChild(
        generator.line(x, y, x + size, y + size * 0.3, {
          stroke: strokeColor,
          strokeWidth: 1.1,
          roughness: 1.4,
          seed
        })
      )
    } else {
      const path = `M ${x} ${y} Q ${x + size * 0.3} ${y - size * 0.25} ${x + size * 0.5} ${y} T ${x + size} ${y}`
      svg.appendChild(
        generator.path(path, {
          stroke: strokeColor,
          strokeWidth: 1.1,
          roughness: 1.4,
          seed
        })
      )
    }
  })

  container.appendChild(svg)
}

onMounted(drawBackground)
watch(() => themeStore.isDark, drawBackground)
</script>

<style scoped>
.hand-drawn-background {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  overflow: hidden;
  pointer-events: none;
  z-index: 0;
}
</style>
