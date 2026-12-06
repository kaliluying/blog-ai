<!--
  HandDrawnCard.vue - 手绘风格卡片组件

  支持：
  - title 属性或 #header 具名插槽自定义标题栏
  - clickable 控制交互指针、键盘无障碍与点击事件
  - hoverEffect 控制悬停微交互（静态容器默认平稳）
-->

<template>
  <HandDrawnBorder
    :roughness="1.15"
    class="hand-drawn-card"
    :class="{
      'is-clickable': clickable,
      'has-hover': clickable || hoverEffect === true
    }"
    :role="clickable ? 'article' : undefined"
    :tabindex="clickable ? 0 : undefined"
    @click="clickable && $emit('click')"
    @keydown.enter="clickable && $emit('click')"
    @keydown.space.prevent="clickable && $emit('click')"
  >
    <div class="card-content">
      <div v-if="title || $slots.header" class="card-header">
        <slot name="header">
          <h3>{{ title }}</h3>
        </slot>
        <HandDrawnDivider />
      </div>

      <slot />
    </div>
  </HandDrawnBorder>
</template>

<script setup lang="ts">
import HandDrawnBorder from './HandDrawnBorder.vue'
import HandDrawnDivider from './HandDrawnDivider.vue'

defineProps<{
  title?: string
  hoverEffect?: boolean
  clickable?: boolean
}>()

defineEmits<{
  click: []
}>()
</script>

<style scoped>
.hand-drawn-card {
  margin: 0;
  cursor: default;
  transition: transform 0.22s ease, filter 0.22s ease;
}

.hand-drawn-card.is-clickable {
  cursor: pointer;
}

.hand-drawn-card.has-hover:hover {
  transform: translateY(-3px) rotate(-0.4deg);
  filter: drop-shadow(3px 4px 0 var(--shadow-color));
}

.card-content {
  padding: 20px;
  background: var(--card-bg);
  color: var(--text-primary);
  border-radius: 6px;
  transition: background-color 0.25s ease, color 0.25s ease;
}

.card-header {
  margin-bottom: 14px;
}

.card-header h3 {
  margin: 0 0 6px 0;
  font-family: var(--font-display);
  font-size: 1.45rem;
  font-weight: 700;
  line-height: 1.35;
  color: var(--text-primary);
}
</style>
