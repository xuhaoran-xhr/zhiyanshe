import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { router } from './router'
import App from './App.vue'
import { initHttp } from './api/client'

import './styles/tokens.css'
import './styles/global.css'

// Electron 下要先等 preload 拿到后端 URL,再发任何请求
initHttp().finally(() => {
  const app = createApp(App)
  app.use(createPinia())
  app.use(router)
  app.mount('#app')
})
