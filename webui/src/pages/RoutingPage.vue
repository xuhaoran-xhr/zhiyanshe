<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import Panel from '@/components/Panel.vue'
import { getJson, postJson } from '@/api/modules'
import { useAppStore } from '@/stores/app'

const app = useAppStore()
const routing = reactive<any>({ mode: 'global', feature_map: {}, scene_map: {}, fallback_api: '' })
const loading = ref(false)
const saving = ref(false)
const features = ['paper_write', 'ai_reduce', 'plagiarism', 'polish', 'correction']
const scenes = ['paper_write.outline', 'paper_write.section', 'ai_reduce.transform', 'plagiarism.transform', 'polish.run_task']

async function load() {
  if (loading.value) return
  loading.value = true
  try {
    await app.refreshApis()
    Object.assign(routing, await getJson('/api/routing/config'))
  } finally {
    loading.value = false
  }
}

onMounted(load)

async function save() {
  if (saving.value) return
  saving.value = true
  try {
    Object.assign(routing, await postJson('/api/routing/config', routing))
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <Panel title="模型路由">
    <div class="stack">
      <div class="field">
        <label>路由模式</label>
        <select v-model="routing.mode" class="select">
          <option value="global">统一模型</option>
          <option value="per_feature">按功能模型</option>
        </select>
      </div>
      <div class="field">
        <label>兜底 API</label>
        <select v-model="routing.fallback_api" class="select">
          <option value="">使用当前激活 API</option>
          <option v-for="api in app.apis" :key="api.id" :value="api.id">{{ api.name }}</option>
        </select>
      </div>
      <div class="page-grid two">
        <Panel title="功能级路由" compact>
          <div class="stack">
            <div v-for="feature in features" :key="feature" class="field">
              <label>{{ feature }}</label>
              <select v-model="routing.feature_map[feature]" class="select">
                <option value="">默认</option>
                <option v-for="api in app.apis" :key="api.id" :value="api.id">{{ api.name }}</option>
              </select>
            </div>
          </div>
        </Panel>
        <Panel title="场景级覆盖" compact>
          <div class="stack">
            <div v-for="scene in scenes" :key="scene" class="field">
              <label>{{ scene }}</label>
              <select v-model="routing.scene_map[scene]" class="select">
                <option value="">默认</option>
                <option v-for="api in app.apis" :key="api.id" :value="api.id">{{ api.name }}</option>
              </select>
            </div>
          </div>
        </Panel>
      </div>
      <button class="btn primary" :disabled="saving || loading" @click="save">
        {{ saving ? '保存中...' : '保存路由' }}
      </button>
    </div>
  </Panel>
</template>
