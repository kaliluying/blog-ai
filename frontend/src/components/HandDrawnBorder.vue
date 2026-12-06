<!--
  HandDrawnBorder.vue - 手绘风格边框组件

  使用 Rough.js 生成手绘风格矩形边框，支持亮/暗主题自适应、
  固定随机种子防抖动以及 rAF 节流的尺寸响应重绘。
-->

<template>
  <div ref="containerRef" class="hand-drawn-border" :class="$attrs.class">
    <slot />
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted, watch } from 'vue'
import rough from 'roughjs'
import { useThemeStore } from '@/stores/theme'

const props = defineProps<{
  roughness?: number
  bowing?: number
  stroke?: string
  strokeWidth?: number
}>()

const containerRef = ref<HTMLElement | null>(null)
const themeStore = useThemeStore()

let resizeObserver: ResizeObserver | null = null
let rafId: number | null = null

const resolveStrokeColor = () => {
  if (props.stroke) return props.stroke
  return themeStore.isDark ? '#64748b' : '#2c3a47'
}

const drawBorder = () => {
  if (!containerRef.value) return

  const element = containerRef.value
  const existingSvgs = element.querySelectorAll('svg.hand-drawn-border-svg')
  existingSvgs.forEach((svg) => svg.remove())

  const rect = element.getBoundingClientRect()
  if (rect.width < 12 || rect.height < 12) return

  const svgNS = 'http://www.w3.org/2000/svg'
  const svg = document.createElementNS(svgNS, 'svg')
  svg.setAttribute('width', `${rect.width}`)
  svg.setAttribute('height', `${rect.height}`)
  svg.setAttribute('aria-hidden', 'true')
  svg.classList.add('hand-drawn-border-svg')

  svg.style.position = 'absolute'
  svg.style.top = '0'
  svg.style.left = '0'
  svg.style.pointerEvents = 'none'
  svg.style.zIndex = '10'

  const generator = rough.svg(svg)
  const options: rough.Options = {
    roughness: props.roughness ?? 1.1,
    bowing: props.bowing ?? 0.6,
    stroke: resolveStrokeColor(),
    strokeWidth: props.strokeWidth ?? 1.8,
    fill: undefined,
    seed: 42
  }

  const node = generator.rectangle(
    3,
    3,
    Math.max(1, rect.width - 6),
    Math.max(1, rect.height - 6),
    options
  )

  svg.appendChild(node)
  element.appendChild(svg)
}

const scheduleDraw = () => {
  if (rafId !== null) {
    cancelAnimationFrame(rafId)
  }
  rafId = requestAnimationFrame(() => {
    rafId = null
    drawBorder()
  })
}

onMounted(() => {
  scheduleDraw()

  resizeObserver = new ResizeObserver(() => {
    scheduleDraw()
  })

  if (containerRef.value) {
    resizeObserver.observe(containerRef.value)
  }
})

onUnmounted(() => {
  if (rafId !== null) {
    cancelAnimationFrame(rafId)
  }
  resizeObserver?.disconnect()
})

watch(
  () => [props.roughness, props.bowing, props.stroke, props.strokeWidth, themeStore.isDark],
  scheduleDraw
)
</script>

<style scoped>
.hand-drawn-border {
  position: relative;
  border-radius: 6px;
}
</style>
