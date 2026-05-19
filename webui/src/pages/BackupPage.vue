<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import Panel from '@/components/Panel.vue'
import { getJson, postJson } from '@/api/modules'

const settings = reactive<any>({
  backup_webdav_url: '',
  backup_webdav_username: '',
  backup_webdav_password: '',
  backup_webdav_auto_enabled: false,
  backup_webdav_auto_interval_sec: 3600,
  backup_webdav_auto_strategy: 'smart_merge',
})
const status = ref('')
const loadingSettings = ref(false)
const saving = ref(false)
const exporting = ref(false)
const importing = ref(false)

onMounted(async () => {
  loadingSettings.value = true
  try {
    const resp: any = await getJson('/api/settings')
    Object.assign(settings, resp.settings || {})
  } finally {
    loadingSettings.value = false
  }
})

async function save() {
  if (saving.value) return
  saving.value = true
  try {
    await postJson('/api/settings', settings)
    status.value = '设置已保存'
  } finally {
    saving.value = false
  }
}

async function exportBackup() {
  if (exporting.value) return
  const path = await window.paperlabBridge?.saveFile?.({
    defaultPath: `paperlab_backup_${new Date().toISOString().slice(0, 10)}.json`,
    filters: [{ name: 'PaperLab Backup', extensions: ['json'] }],
  })
  if (!path) return
  exporting.value = true
  try {
    const resp: any = await postJson('/api/backup/export', { path })
    status.value = resp.message
  } finally {
    exporting.value = false
  }
}

async function importBackup() {
  if (importing.value) return
  const path = await window.paperlabBridge?.openFile?.({
    filters: [{ name: 'PaperLab Backup', extensions: ['json'] }],
  })
  if (!path) return
  importing.value = true
  try {
    const resp: any = await postJson('/api/backup/import', { path })
    status.value = resp.message
  } finally {
    importing.value = false
  }
}
</script>

<template>
  <div class="page-grid two">
    <Panel title="本地备份">
      <div class="stack">
        <p class="muted">导出会打包当前本地数据目录；导入会覆盖同名文件。</p>
        <div class="toolbar">
          <button class="btn primary" :disabled="exporting" @click="exportBackup">
            {{ exporting ? '导出中...' : '导出备份' }}
          </button>
          <button class="btn" :disabled="importing" @click="importBackup">
            {{ importing ? '导入中...' : '导入备份' }}
          </button>
        </div>
        <div v-if="status" class="alert">{{ status }}</div>
      </div>
    </Panel>

    <Panel title="WebDAV 设置">
      <div class="stack">
        <div class="field"><label>WebDAV URL</label><input v-model="settings.backup_webdav_url" class="input" /></div>
        <div class="form-grid">
          <div class="field"><label>用户名</label><input v-model="settings.backup_webdav_username" class="input" /></div>
          <div class="field"><label>密码</label><input v-model="settings.backup_webdav_password" class="input" type="password" /></div>
          <div class="field"><label>自动同步间隔秒</label><input v-model.number="settings.backup_webdav_auto_interval_sec" class="input" type="number" min="300" /></div>
          <div class="field"><label>同步策略</label><select v-model="settings.backup_webdav_auto_strategy" class="select"><option value="smart_merge">智能合并</option><option value="upload_only">仅上传</option><option value="download_only">仅下载</option></select></div>
        </div>
        <label class="row"><input v-model="settings.backup_webdav_auto_enabled" type="checkbox" /> 启用自动同步</label>
        <button class="btn primary" :disabled="saving || loadingSettings" @click="save">
          {{ saving ? '保存中...' : '保存 WebDAV 配置' }}
        </button>
      </div>
    </Panel>
  </div>
</template>
