/**
 * Vue 3 应用入口文件
 *
 * 仅按需注册全局壳层与首页必需的基础 Naive UI 组件，
 * 其余重型组件（表格、日期选择器、弹窗、折叠面板、评论控件等）随异步路由按需加载。
 */

import { createApp } from 'vue'
import { createPinia } from 'pinia'
import {
  create,
  NConfigProvider,
  NMessageProvider,
  NNotificationProvider,
  NDialogProvider,
  NLoadingBarProvider,
  NButton,
  NIcon,
  NInput,
  NTag,
  NSkeleton,
  NPagination,
  NDropdown,
  NSpin
} from 'naive-ui'

import App from './App.vue'
import router from './router'
import { useThemeStore } from './stores/theme'

const naive = create({
  components: [
    NConfigProvider,
    NMessageProvider,
    NNotificationProvider,
    NDialogProvider,
    NLoadingBarProvider,
    NButton,
    NIcon,
    NInput,
    NTag,
    NSkeleton,
    NPagination,
    NDropdown,
    NSpin
  ]
})

const app = createApp(App)

app.use(createPinia())
app.use(naive)
app.use(router)

const themeStore = useThemeStore()
themeStore.init()

app.mount('#app')
