<script setup lang="ts">
import { onMounted, ref } from 'vue'
import Panel from '@/components/Panel.vue'
import { deleteJson, getJson, postJson } from '@/api/modules'

const records = ref<any[]>([])
const selected = ref<any>(null)
const moduleFilter = ref('')
const loading = ref(false)
const clearing = ref(false)
const deletingId = ref<number | null>(null)

async function load() {
  if (loading.value) return
  loading.value = true
  try {
    const resp: any = await getJson('/api/history/list', { module: moduleFilter.value, limit: 200 })
    records.value = resp.records || []
    selected.value = records.value[0] || null
  } finally {
    loading.value = false
  }
}

async function remove(id: number) {
  if (deletingId.value !== null) return
  deletingId.value = id
  try {
    await deleteJson(`/api/history/${id}`)
    records.value = records.value.filter((record) => record.id !== id)
    if (selected.value?.id === id) selected.value = records.value[0] || null
  } finally {
    deletingId.value = null
  }
}

async function clearAll() {
  if (clearing.value) return
  clearing.value = true
  try {
    await postJson('/api/history/clear')
    records.value = []
    selected.value = null
  } finally {
    clearing.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="page-grid two">
    <Panel title="记录列表">
      <template #actions>
        <button class="btn small" :disabled="clearing || loading" @click="clearAll">
          {{ clearing ? '清空中' : '清空' }}
        </button>
      </template>
      <div class="stack">
        <div class="field"><label>模块筛选</label><input v-model="moduleFilter" class="input" :disabled="loading" @change="load" /></div>
        <div v-if="loading" class="alert info">历史记录加载中...</div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>时间</th><th>模块</th><th>操作</th><th></th></tr></thead>
            <tbody>
              <tr v-for="record in records" :key="record.id" @click="selected = record">
                <td class="mono-small">{{ record.time }}</td>
                <td>{{ record.module }}</td>
                <td>{{ record.operation }}</td>
                <td>
                  <button class="btn small" :disabled="deletingId !== null" @click.stop="remove(record.id)">
                    {{ deletingId === record.id ? '删除中' : '删除' }}
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </Panel>

    <Panel title="详情">
      <div v-if="selected" class="stack">
        <div class="row"><strong>{{ selected.paper_title }}</strong><span class="badge">{{ selected.word_count }} 字</span></div>
        <div class="section-title">输入</div>
        <div class="result-box">{{ selected.input_full || selected.input }}</div>
        <div class="section-title">输出</div>
        <div class="result-box">{{ selected.output_full || selected.output }}</div>
      </div>
      <div v-else class="muted">选择一条历史记录查看详情。</div>
    </Panel>
  </div>
</template>
