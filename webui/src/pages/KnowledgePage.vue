<script setup lang="ts">
import { onMounted, ref } from 'vue'
import Panel from '@/components/Panel.vue'
import { deleteJson, getJson, patchJson, postJson } from '@/api/modules'

const projects = ref<any[]>([])
const documents = ref<any[]>([])
const selectedProject = ref('')
const newName = ref('')
const newDesc = ref('')
const importPath = ref('')
const loadingProjects = ref(false)
const loadingDocs = ref(false)
const creating = ref(false)
const activatingId = ref('')
const importing = ref(false)
const togglingId = ref('')
const deletingId = ref('')

async function load() {
  if (loadingProjects.value) return
  loadingProjects.value = true
  try {
    const resp: any = await getJson('/api/knowledge/projects')
    projects.value = resp.projects || []
    selectedProject.value = selectedProject.value || resp.active_project?.id || projects.value[0]?.id || ''
    await loadDocs()
  } finally {
    loadingProjects.value = false
  }
}

async function loadDocs() {
  if (loadingDocs.value) return
  loadingDocs.value = true
  try {
    const resp: any = await getJson('/api/knowledge/documents', { project_id: selectedProject.value })
    documents.value = resp.documents || []
  } finally {
    loadingDocs.value = false
  }
}

async function createProject() {
  if (creating.value) return
  creating.value = true
  try {
    await postJson('/api/knowledge/projects', { name: newName.value, description: newDesc.value })
    newName.value = ''
    newDesc.value = ''
    await load()
  } finally {
    creating.value = false
  }
}

async function setActive(id: string) {
  if (activatingId.value) return
  activatingId.value = id
  try {
    await postJson(`/api/knowledge/projects/${id}/active`)
    selectedProject.value = id
    projects.value = projects.value.map((project) => ({ ...project, active: project.id === id }))
    await loadDocs()
  } finally {
    activatingId.value = ''
  }
}

async function importDoc() {
  if (importing.value) return
  importing.value = true
  try {
    await postJson('/api/knowledge/documents/import', { project_id: selectedProject.value, path: importPath.value })
    importPath.value = ''
    await loadDocs()
  } finally {
    importing.value = false
  }
}

async function toggleDoc(doc: any) {
  if (togglingId.value) return
  togglingId.value = doc.id
  try {
    await patchJson(`/api/knowledge/documents/${doc.id}`, { enabled: !doc.enabled })
    doc.enabled = !doc.enabled
  } finally {
    togglingId.value = ''
  }
}

async function deleteDoc(doc: any) {
  if (deletingId.value) return
  deletingId.value = doc.id
  try {
    await deleteJson(`/api/knowledge/documents/${doc.id}`)
    documents.value = documents.value.filter((item) => item.id !== doc.id)
  } finally {
    deletingId.value = ''
  }
}

onMounted(load)
</script>

<template>
  <div class="page-grid two">
    <Panel title="项目">
      <div class="stack">
        <div class="form-grid">
          <div class="field"><label>项目名称</label><input v-model="newName" class="input" /></div>
          <div class="field"><label>描述</label><input v-model="newDesc" class="input" /></div>
        </div>
        <button class="btn primary" :disabled="!newName || creating || loadingProjects" @click="createProject">
          {{ creating ? '创建中...' : '新建项目' }}
        </button>
        <div class="card-list">
          <div v-for="project in projects" :key="project.id" class="list-item">
            <div class="row"><strong>{{ project.name }}</strong><span v-if="project.active" class="badge red">当前</span></div>
            <div class="muted">{{ project.description }}</div>
            <div class="toolbar" style="margin-top: 10px">
              <button class="btn small" :disabled="loadingDocs" @click="selectedProject = project.id; loadDocs()">查看资料</button>
              <button class="btn small" :disabled="!!activatingId || project.active" @click="setActive(project.id)">
                {{ activatingId === project.id ? '设置中' : '设为当前' }}
              </button>
            </div>
          </div>
        </div>
      </div>
    </Panel>

    <Panel title="资料">
      <div class="stack">
        <div class="field"><label>导入文件路径</label><input v-model="importPath" class="input" placeholder="docx / pdf / txt 路径" /></div>
        <button class="btn primary" :disabled="!selectedProject || !importPath || importing" @click="importDoc">
          {{ importing ? '导入中...' : '导入资料' }}
        </button>
        <div v-if="loadingDocs" class="alert info">资料加载中...</div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>标题</th><th>类型</th><th>字数</th><th>状态</th><th></th></tr></thead>
            <tbody>
              <tr v-for="doc in documents" :key="doc.id">
                <td>{{ doc.title }}</td>
                <td>{{ doc.source_type }}</td>
                <td>{{ doc.char_count }}</td>
                <td>{{ doc.enabled ? '启用' : '停用' }}</td>
                <td class="toolbar">
                  <button class="btn small" :disabled="!!togglingId" @click="toggleDoc(doc)">
                    {{ togglingId === doc.id ? '切换中' : '切换' }}
                  </button>
                  <button class="btn small" :disabled="!!deletingId" @click="deleteDoc(doc)">
                    {{ deletingId === doc.id ? '删除中' : '删除' }}
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </Panel>
  </div>
</template>
