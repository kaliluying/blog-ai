<!--
  HandDrawnIcon.vue - 手绘风格图标组件

  使用 Rough.js 绘制手绘图标，支持暗黑模式高对比度自适应。
-->

<template>
  <div ref="iconRef" class="hand-drawn-icon" aria-hidden="true"></div>
</template>

<script setup lang="ts">
import { ref, onMounted, watch } from 'vue'
import rough from 'roughjs'
import { useThemeStore } from '@/stores/theme'

const props = defineProps<{
  type: 'star' | 'heart' | 'bookmark' | 'comment' | 'tag'
  size?: number
}>()

const iconRef = ref<HTMLElement | null>(null)
const themeStore = useThemeStore()

const getStrokeColor = (defaultColor: string) => {
  if (!themeStore.isDark) return defaultColor
  switch (defaultColor) {
    case '#2c3a47':
      return '#cbd5e1'
    case '#c2593f':
      return '#e07a5f'
    case '#2b6cb0':
      return '#63b3ed'
    default:
      return defaultColor
  }
}

const icons: Record<string, (x: number, y: number, size: number) => SVGElement[]> = {
  star: (x, y, size) => {
    const generator = rough.svg(document.createElementNS('http://www.w3.org/2000/svg', 'svg'))
    const points: [number, number][] = []
    const outerRadius = size / 2
    const innerRadius = size / 4

    for (let i = 0; i < 5; i++) {
      const angle = (i * 4 * Math.PI) / 5 - Math.PI / 2
      points.push([x + outerRadius * Math.cos(angle), y + outerRadius * Math.sin(angle)])
      points.push([
        x + innerRadius * Math.cos(angle + Math.PI / 5),
        y + innerRadius * Math.sin(angle + Math.PI / 5)
      ])
    }

    return [
      generator.polygon(points, {
        stroke: getStrokeColor('#2c3a47'),
        strokeWidth: 1.8,
        fill: themeStore.isDark ? 'rgba(224, 122, 95, 0.22)' : 'rgba(194, 89, 63, 0.16)',
        fillStyle: 'solid',
        roughness: 1.2,
        seed: 7
      })
    ]
  },

  heart: (x, y, size) => {
    const generator = rough.svg(document.createElementNS('http://www.w3.org/2000/svg', 'svg'))
    const path = `M ${x} ${y + size * 0.3}
      C ${x - size * 0.5} ${y - size * 0.2}, ${x - size * 0.5} ${y + size * 0.4}, ${x} ${y + size * 0.8}
      C ${x + size * 0.5} ${y + size * 0.4}, ${x + size * 0.5} ${y - size * 0.2}, ${x} ${y + size * 0.3}`

    return [
      generator.path(path, {
        stroke: getStrokeColor('#c2593f'),
        strokeWidth: 1.8,
        fill: 'none',
        roughness: 1,
        seed: 7
      })
    ]
  },

  bookmark: (x, y, size) => {
    const generator = rough.svg(document.createElementNS('http://www.w3.org/2000/svg', 'svg'))
    return [
      generator.path(
        `M ${x - size * 0.3} ${y - size * 0.4}
         L ${x - size * 0.3} ${y + size * 0.4}
         L ${x} ${y + size * 0.2}
         L ${x + size * 0.3} ${y + size * 0.4}
         L ${x + size * 0.3} ${y - size * 0.4}
         Z`,
        {
          stroke: getStrokeColor('#2c3a47'),
          strokeWidth: 1.8,
          fill: themeStore.isDark ? '#d69e2e' : '#f6ad55',
          fillStyle: 'hachure',
          roughness: 1.3,
          seed: 7
        }
      )
    ]
  },

  comment: (x, y, size) => {
    const generator = rough.svg(document.createElementNS('http://www.w3.org/2000/svg', 'svg'))
    return [
      generator.rectangle(x - size * 0.4, y - size * 0.3, size * 0.8, size * 0.6, {
        stroke: getStrokeColor('#2c3a47'),
        strokeWidth: 1.8,
        fill: 'none',
        roughness: 1.2,
        seed: 7
      })
    ]
  },

  tag: (x, y, size) => {
    const generator = rough.svg(document.createElementNS('http://www.w3.org/2000/svg', 'svg'))
    return [
      generator.path(
        `M ${x - size * 0.3} ${y - size * 0.35}
         L ${x + size * 0.2} ${y - size * 0.35}
         L ${x + size * 0.4} ${y}
         L ${x + size * 0.2} ${y + size * 0.35}
         L ${x - size * 0.3} ${y + size * 0.35}
         Z`,
        {
          stroke: getStrokeColor('#2b6cb0'),
          strokeWidth: 1.8,
          fill: 'none',
          roughness: 1.3,
          seed: 7
        }
      )
    ]
  }
}

const drawIcon = () => {
  if (!iconRef.value) return

  const element = iconRef.value
  const size = props.size || 24
  element.innerHTML = ''

  const svgNS = 'http://www.w3.org/2000/svg'
  const svg = document.createElementNS(svgNS, 'svg')
  svg.setAttribute('width', `${size}`)
  svg.setAttribute('height', `${size}`)
  svg.style.display = 'block'

  const nodes = icons[props.type]?.(size / 2, size / 2, size) || []
  nodes.forEach((node) => svg.appendChild(node))

  element.appendChild(svg)
}

onMounted(drawIcon)
watch(() => [props.type, props.size, themeStore.isDark], drawIcon)
</script>

<style scoped>
.hand-drawn-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
</style>
