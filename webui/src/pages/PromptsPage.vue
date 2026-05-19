<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import Panel from '@/components/Panel.vue'
import { getJson, postJson } from '@/api/modules'

const pages = ref<any[]>([])
const scene = ref<any>(null)
const sceneId = ref('')
const loadingPages = ref(false)
const loadingScene = ref(false)
const saving = ref(false)
const activatingId = ref('')
const form = reactive({ prompt_id: '', name: '', description: '', mode: 'template', content: '' })

async function loadPages() {
  if (loadingPages.value) return
  loadingPages.value = true
  try {
    const resp: any = await getJson('/api/prompts/pages')
    pages.value = resp.pages || []
    if (!sceneId.value && pages.value[0]?.scenes?.[0]?.id) await loadScene(pages.value[0].scenes[0].id)
  } finally {
    loadingPages.value = false
  }
}

async function loadScene(id: string) {
  if (loadingScene.value) return
  sceneId.value = id
  loadingScene.value = true
  try {
    scene.value = await getJson(`/api/prompts/scenes/${id}`)
    const activeId = scene.value.state.active_prompt_id
    const prompt = (scene.value.state.prompts || []).find((p: any) => p.id === activeId) || scene.value.state.prompts?.[0]
    if (prompt) edit(prompt)
  } finally {
    loadingScene.value = false
  }
}

function edit(prompt: any) {
  form.prompt_id = prompt.id
  form.name = prompt.name
  form.description = prompt.description || ''
  form.mode = prompt.mode || 'template'
  form.content = prompt.content || ''
}

async function save() {
  if (saving.value) return
  saving.value = true
  try {
    await postJson('/api/prompts/save', { scene_id: sceneId.value, ...form })
    await loadScene(sceneId.value)
  } finally {
    saving.value = false
  }
}

async function activate(promptId: string) {
  if (activatingId.value) return
  activatingId.value = promptId
  try {
    await postJson('/api/prompts/activate', { scene_id: sceneId.value, prompt_id: promptId })
    await loadScene(sceneId.value)
  } finally {
    activatingId.value = ''
  }
}

onMounted(loadPages)
</script>

<template>
  <div class="page-grid two">
    <Panel title="场景">
      <div class="card-list">
        <div v-for="page in pages" :key="page.page_id" class="list-item">
          <strong>{{ page.label }}</strong>
          <div class="toolbar" style="margin-top: 10px">
            <button v-for="s in page.scenes" :key="s.id" class="btn small" :class="{ primary: s.id === sceneId }" :disabled="loadingScene" @click="loadScene(s.id)">
              {{ s.label || s.id }}
            </button>
          </div>
        </div>
      </div>
    </Panel>

    <Panel title="提示词编辑">
      <div v-if="scene" class="stack">
        <div class="card-list">
          <div v-for="prompt in scene.state.prompts" :key="prompt.id" class="list-item">
            <div class="row">
              <strong>{{ prompt.name }}</strong>
              <span v-if="prompt.id === scene.state.active_prompt_id" class="badge red">激活</span>
            </div>
            <div class="toolbar" style="margin-top: 10px">
              <button class="btn small" @click="edit(prompt)">编辑</button>
              <button class="btn small" :disabled="!!activatingId || prompt.id === scene.state.active_prompt_id" @click="activate(prompt.id)">
                {{ activatingId === prompt.id ? '激活中' : '激活' }}
              </button>
            </div>
          </div>
        </div>
        <div class="form-grid">
          <div class="field"><label>名称</label><input v-model="form.name" class="input" /></div>
          <div class="field"><label>说明</label><input v-model="form.description" class="input" /></div>
        </div>
        <div class="field"><label>模板内容</label><textarea v-model="form.content" class="textarea tall" /></div>
        <button class="btn primary" :disabled="saving || loadingScene" @click="save">
          {{ saving ? '保存中...' : '保存提示词' }}
        </button>
      </div>
    </Panel>
  </div>
</template>
