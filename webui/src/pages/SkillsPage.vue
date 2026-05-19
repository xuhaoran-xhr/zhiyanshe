<script setup lang="ts">
import { onMounted, ref } from 'vue'
import Panel from '@/components/Panel.vue'
import { deleteJson, getJson, patchJson, postJson } from '@/api/modules'

const skills = ref<any[]>([])
const installPath = ref('')
const actionResult = ref('')
const loading = ref(false)
const installing = ref(false)
const togglingId = ref('')
const testingId = ref('')
const deletingId = ref('')

async function load() {
  if (loading.value) return
  loading.value = true
  try {
    const resp: any = await getJson('/api/skills/installed')
    skills.value = resp.skills || []
  } finally {
    loading.value = false
  }
}

async function install() {
  if (installing.value) return
  installing.value = true
  try {
    await postJson('/api/skills/install', { path: installPath.value, source_type: installPath.value.endsWith('.zip') ? 'zip' : 'directory' })
    installPath.value = ''
    await load()
  } finally {
    installing.value = false
  }
}

async function toggle(skill: any) {
  if (togglingId.value) return
  togglingId.value = skill.id
  try {
    await patchJson(`/api/skills/${skill.id}`, { enabled: !skill.enabled })
    skill.enabled = !skill.enabled
  } finally {
    togglingId.value = ''
  }
}

async function runFirstAction(skill: any) {
  if (testingId.value) return
  const action = skill.manifest?.actions?.[0]
  if (!action) return
  testingId.value = skill.id
  try {
    const resp: any = await postJson('/api/skills/action', { skill_id: skill.id, action_id: action.id, inputs: {} })
    actionResult.value = JSON.stringify(resp.result, null, 2)
  } finally {
    testingId.value = ''
  }
}

async function remove(skill: any) {
  if (deletingId.value) return
  deletingId.value = skill.id
  try {
    await deleteJson(`/api/skills/${skill.id}`)
    skills.value = skills.value.filter((item) => item.id !== skill.id)
  } finally {
    deletingId.value = ''
  }
}

onMounted(load)
</script>

<template>
  <div class="page-grid two">
    <Panel title="已安装技能">
      <div class="card-list">
        <div v-for="skill in skills" :key="skill.id" class="list-item">
          <div class="row"><strong>{{ skill.name || skill.id }}</strong><span class="badge" :class="{ red: skill.enabled }">{{ skill.enabled ? '启用' : '停用' }}</span></div>
          <div class="muted">{{ skill.description }}</div>
          <div class="toolbar" style="margin-top: 10px">
            <button class="btn small" :disabled="!!togglingId" @click="toggle(skill)">
              {{ togglingId === skill.id ? '切换中' : '切换启用' }}
            </button>
            <button class="btn small" :disabled="!!testingId || !skill.manifest?.actions?.length" @click="runFirstAction(skill)">
              {{ testingId === skill.id ? '测试中' : '测试动作' }}
            </button>
            <button class="btn small" :disabled="!!deletingId" @click="remove(skill)">
              {{ deletingId === skill.id ? '删除中' : '删除' }}
            </button>
          </div>
        </div>
        <div v-if="!skills.length" class="muted">暂无安装技能。</div>
      </div>
    </Panel>
    <Panel title="安装与测试">
      <div class="stack">
        <div class="field"><label>技能目录或 ZIP 路径</label><input v-model="installPath" class="input" /></div>
        <button class="btn primary" :disabled="!installPath || installing" @click="install">
          {{ installing ? '安装中...' : '安装技能' }}
        </button>
        <div class="section-title">动作结果</div>
        <div class="result-box">{{ actionResult || '动作测试结果会显示在这里。' }}</div>
      </div>
    </Panel>
  </div>
</template>
