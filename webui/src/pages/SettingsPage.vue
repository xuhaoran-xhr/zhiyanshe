<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import Panel from '@/components/Panel.vue'
import {
  disableApiSync,
  enableApiSync,
  fetchApiModels,
  fetchApiPresets,
  fetchApiSyncStatus,
  pullApiSync,
  pushApiSync,
  type ApiPreset,
  type ApiProtocol,
  type ApiSyncStatus,
} from '@/api/config'
import { useAppStore } from '@/stores/app'

const app = useAppStore()
const testingId = ref('')
const testResult = ref<any>(null)
const saving = ref(false)
const activatingId = ref('')
const deletingId = ref('')
const presets = ref<ApiPreset[]>([])
const protocols = ref<ApiProtocol[]>([])
const modelCandidates = ref<string[]>([])
const loadingModels = ref(false)
const modelError = ref('')
const manualModelMode = ref(false)
const syncStatus = ref<ApiSyncStatus | null>(null)
const syncing = ref('')
const syncPassword = ref('')
const showSyncPassword = ref(false)
const pendingSyncAction = ref<'push' | 'pull' | 'enable' | ''>('')
const form = reactive({
  api_id: '',
  preset_id: 'openai',
  api_format: 'openai_chat_completions',
  name: '',
  handler: 'openai',
  service_provider: 'openai',
  base_url: '',
  api_key: '',
  model: '',
})

const selectedPreset = computed(() => presets.value.find((item) => item.id === form.preset_id))
const selectedProtocol = computed(() => protocols.value.find((item) => item.id === form.api_format))
const syncLabel = computed(() => {
  const state = syncStatus.value
  if (!state) return '检查中'
  if (!state.logged_in) return '未登录'
  if (!state.enabled) return '未启用'
  if (state.needs_password) return '需验证密码'
  if (state.pending_push) return '待上传'
  if (state.last_error) return '离线'
  return '已同步'
})
const syncTime = computed(() => {
  const ts = syncStatus.value?.last_synced_at || 0
  return ts ? new Date(ts * 1000).toLocaleString() : '尚未同步'
})
const fallbackModels: Record<string, string[]> = {
  openai: ['gpt-4o', 'gpt-4o-mini', 'gpt-4.1', 'gpt-4.1-mini', 'o4-mini', 'o3'],
  claude: [
    'claude-sonnet-4-6',
    'claude-opus-4-1',
    'claude-opus-4-0',
    'claude-sonnet-4-0',
    'claude-3-7-sonnet-latest',
    'claude-3-5-sonnet-latest',
    'claude-3-5-haiku-latest',
  ],
  gemini: ['gemini-2.5-pro', 'gemini-2.5-flash', 'gemini-2.0-flash', 'gemini-1.5-pro'],
  openrouter: [
    'openai/gpt-4o-mini',
    'anthropic/claude-sonnet-4',
    'google/gemini-2.5-flash',
    'deepseek/deepseek-chat',
  ],
  deepseek: ['deepseek-chat', 'deepseek-reasoner'],
  newapi: ['gpt-4o', 'gpt-4o-mini', 'claude-sonnet-4-6', 'gemini-2.5-flash', 'deepseek-chat'],
  sub2api: ['gpt-4o', 'gpt-4o-mini', 'claude-sonnet-4-6', 'gemini-2.5-flash', 'deepseek-chat'],
}

const modelOptions = computed(() => {
  const seen = new Set<string>()
  const values = [
    form.model,
    ...(modelCandidates.value || []),
    ...(selectedPreset.value?.static_models || []),
    ...(fallbackModels[form.preset_id] || fallbackModels[form.service_provider] || []),
    selectedPreset.value?.model || '',
  ]
  return values
    .map((item) => String(item || '').trim())
    .filter((item) => {
      if (!item || seen.has(item)) return false
      seen.add(item)
      return true
    })
})

function defaultModelForPreset(preset: ApiPreset) {
  const candidates = [
    preset.model,
    ...(preset.static_models || []),
    ...(fallbackModels[preset.id] || []),
  ]
  return candidates.map((item) => String(item || '').trim()).find(Boolean) || ''
}

onMounted(async () => {
  const [presetResp] = await Promise.all([fetchApiPresets(), app.refreshApis(), loadSyncStatus()])
  presets.value = presetResp.presets
  protocols.value = presetResp.protocols
  applyPreset(form.preset_id)
})

async function loadSyncStatus() {
  syncStatus.value = await fetchApiSyncStatus()
}

function resetModelState() {
  modelCandidates.value = []
  modelError.value = ''
  manualModelMode.value = false
}

function applyProtocol(apiFormat = form.api_format) {
  const protocol = protocols.value.find((item) => item.id === apiFormat)
  if (!protocol) return
  form.api_format = protocol.id
  form.handler = protocol.handler_name || form.handler || 'openai'
}

function applyPreset(presetId: string) {
  const preset = presets.value.find((item) => item.id === presetId)
  if (!preset) return
  resetModelState()
  form.preset_id = preset.id
  form.api_format = preset.api_format || form.api_format
  form.handler = preset.handler_name || form.handler || 'openai'
  form.service_provider = preset.id
  form.base_url = preset.base_url || ''
  form.model = defaultModelForPreset(preset)
  if (!form.name || !form.api_id) form.name = preset.label
}

function edit(api: any) {
  form.api_id = api.id
  form.preset_id = api.provider || 'custom'
  form.name = api.name
  form.handler = api.handler || 'openai'
  form.service_provider = api.provider || api.handler || 'openai'
  const preset = presets.value.find((item) => item.id === form.preset_id)
  form.api_format = preset?.api_format || 'openai_chat_completions'
  form.base_url = api.base_url || ''
  form.model = api.model || ''
  form.api_key = ''
  resetModelState()
}

function reset() {
  form.api_id = ''
  form.preset_id = 'openai'
  form.api_format = 'openai_chat_completions'
  form.name = ''
  form.handler = 'openai'
  form.service_provider = 'openai'
  form.base_url = ''
  form.api_key = ''
  form.model = ''
  applyPreset(form.preset_id)
}

function apiPayload() {
  const preset = selectedPreset.value
  return {
    ...form,
    provider_type: form.service_provider || form.preset_id,
    api_format: form.api_format,
    auth_field: preset?.auth_field || 'Authorization',
    auth_value_mode: preset?.auth_value_mode || 'bearer',
    website: preset?.website || '',
  }
}

async function refreshModels() {
  if (loadingModels.value) return
  modelError.value = ''
  loadingModels.value = true
  try {
    const resp = await fetchApiModels(apiPayload())
    if (!resp.ok) {
      modelError.value = resp.message || '模型列表获取失败，可先使用下拉推荐或手动填写。'
      return
    }
    modelCandidates.value = resp.models || []
    if (!form.model && modelOptions.value.length) form.model = modelOptions.value[0]
    if (!modelCandidates.value.length) modelError.value = '服务商没有返回模型列表，可使用推荐模型或手动填写。'
  } catch (err) {
    modelError.value = (err as Error).message || '模型列表获取失败'
  } finally {
    loadingModels.value = false
  }
}

async function save() {
  if (saving.value) return
  saving.value = true
  try {
    await app.saveApi(apiPayload())
    await loadSyncStatus().catch(() => undefined)
    reset()
  } finally {
    saving.value = false
  }
}

async function test(apiId: string) {
  if (testingId.value) return
  testingId.value = apiId
  testResult.value = null
  try {
    testResult.value = { apiId, ...(await app.testConnection(apiId)) }
  } finally {
    testingId.value = ''
  }
}

async function setActive(apiId: string) {
  if (activatingId.value) return
  activatingId.value = apiId
  try {
    await app.setActiveApi(apiId)
    await loadSyncStatus().catch(() => undefined)
  } finally {
    activatingId.value = ''
  }
}

async function deleteApi(apiId: string) {
  if (deletingId.value) return
  deletingId.value = apiId
  try {
    await app.deleteApi(apiId)
    await loadSyncStatus().catch(() => undefined)
  } finally {
    deletingId.value = ''
  }
}

async function runSync(action: 'push' | 'pull' | 'enable' | 'disable') {
  if (syncing.value) return
  if (action !== 'push' && action !== 'disable' && syncStatus.value?.needs_password && !syncPassword.value) {
    pendingSyncAction.value = action
    showSyncPassword.value = true
    return
  }
  syncing.value = action
  try {
    const password = syncPassword.value
    if (action === 'push') syncStatus.value = await pushApiSync(password)
    if (action === 'pull') {
      syncStatus.value = await pullApiSync(password)
      await app.refreshApis()
    }
    if (action === 'enable') {
      syncStatus.value = await enableApiSync(password)
      await app.refreshApis()
    }
    if (action === 'disable') syncStatus.value = await disableApiSync()
    await loadSyncStatus().catch(() => undefined)
    if (!syncStatus.value?.needs_password) {
      syncPassword.value = ''
      showSyncPassword.value = false
      pendingSyncAction.value = ''
    }
  } finally {
    syncing.value = ''
  }
}

async function confirmSyncPassword() {
  if (!pendingSyncAction.value || !syncPassword.value || syncing.value) return
  const action = pendingSyncAction.value
  showSyncPassword.value = false
  await runSync(action)
}
</script>

<template>
  <div class="page-grid two">
    <Panel title="API 列表">
      <div class="sync-bar">
        <div>
          <div class="eyebrow">账号同步</div>
          <strong>{{ syncLabel }}</strong>
          <span class="muted"> · {{ syncTime }}</span>
          <div v-if="syncStatus?.needs_password" class="mono-small muted">首次安全同步需要输入一次登录密码，用来加密同步密钥。</div>
          <div v-if="syncStatus?.last_error" class="mono-small muted">{{ syncStatus.last_error }}</div>
        </div>
        <div class="toolbar">
          <button class="btn small" :disabled="!!syncing || !syncStatus?.logged_in" @click="runSync('push')">
            {{ syncing === 'push' ? '上传中' : '立即同步' }}
          </button>
          <button class="btn small" :disabled="!!syncing || !syncStatus?.logged_in" @click="runSync('pull')">
            {{ syncing === 'pull' ? '恢复中' : '从云端恢复' }}
          </button>
          <button v-if="syncStatus?.enabled" class="btn small" :disabled="!!syncing" @click="runSync('disable')">关闭同步</button>
          <button v-else class="btn small primary" :disabled="!!syncing" @click="runSync('enable')">开启同步</button>
        </div>
      </div>
      <div v-if="showSyncPassword" class="sync-password">
        <div class="field">
          <label>登录密码</label>
          <input
            v-model="syncPassword"
            class="input"
            type="password"
            autocomplete="current-password"
            placeholder="输入账号登录密码后继续同步"
            @keyup.enter="confirmSyncPassword"
          />
        </div>
        <div class="toolbar">
          <button class="btn small primary" :disabled="!syncPassword || !!syncing" @click="confirmSyncPassword">
            {{ syncing ? '同步中' : '继续同步' }}
          </button>
          <button class="btn small" :disabled="!!syncing" @click="showSyncPassword = false">取消</button>
        </div>
      </div>
      <div class="card-list">
        <div v-for="api in app.apis" :key="api.id" class="list-item">
          <div class="row">
            <strong>{{ api.name }}</strong>
            <span v-if="api.is_active" class="badge red">激活</span>
            <span class="badge">{{ api.model || '未指定模型' }}</span>
          </div>
          <div class="mono-small muted">{{ api.base_url || '(默认 endpoint)' }}</div>
          <div class="toolbar" style="margin-top: 12px">
            <button class="btn small primary" :disabled="api.is_active || !!activatingId" @click="setActive(api.id)">
              {{ activatingId === api.id ? '设置中' : '设为激活' }}
            </button>
            <button class="btn small" @click="edit(api)">编辑</button>
            <button class="btn small" :disabled="!!testingId" @click="test(api.id)">{{ testingId === api.id ? '测试中' : '测试' }}</button>
            <button class="btn small" :disabled="!!deletingId" @click="deleteApi(api.id)">
              {{ deletingId === api.id ? '删除中' : '删除' }}
            </button>
          </div>
          <div v-if="testResult?.apiId === api.id" class="alert" :class="{ error: !testResult.ok }" style="margin-top: 12px">
            {{ testResult.message }} <span v-if="testResult.detail">{{ testResult.detail }}</span>
          </div>
        </div>
        <div v-if="!app.apis.length" class="muted">暂无 API 配置。</div>
      </div>
    </Panel>

    <Panel :title="form.api_id ? '编辑 API' : '新增 API'">
      <div class="stack">
        <div class="form-grid">
          <div class="field">
            <label>供应商预设</label>
            <select v-model="form.preset_id" class="select" @change="applyPreset(form.preset_id)">
              <option v-for="preset in presets" :key="preset.id" :value="preset.id">{{ preset.label }}</option>
            </select>
          </div>
          <div class="field">
            <label>协议格式</label>
            <select v-model="form.api_format" class="select" @change="applyProtocol(form.api_format)">
              <option v-for="protocol in protocols" :key="protocol.id" :value="protocol.id">{{ protocol.label }}</option>
            </select>
          </div>
          <div class="field"><label>名称</label><input v-model="form.name" class="input" /></div>
          <div class="field"><label>Handler</label><input v-model="form.handler" class="input" readonly /></div>
          <div class="field"><label>服务商</label><input v-model="form.service_provider" class="input" readonly /></div>
          <div class="field">
            <label>模型</label>
            <div class="model-picker">
              <select v-if="modelOptions.length && !manualModelMode" v-model="form.model" class="select">
                <option v-for="model in modelOptions" :key="model" :value="model">{{ model }}</option>
              </select>
              <input v-else v-model="form.model" class="input" placeholder="输入模型 ID" />
              <div class="model-actions">
                <button class="btn small" :disabled="loadingModels || !form.base_url" @click="refreshModels">
                  {{ loadingModels ? '刷新中' : '刷新模型' }}
                </button>
                <button class="btn small" @click="manualModelMode = !manualModelMode">
                  {{ manualModelMode ? '选择列表' : '手动输入' }}
                </button>
              </div>
            </div>
            <div v-if="modelError" class="field-hint error">{{ modelError }}</div>
            <div v-else class="field-hint">
              {{ modelCandidates.length ? `已获取 ${modelCandidates.length} 个模型` : '可直接选择常用模型，也可填写 API Key 后刷新服务商模型列表。' }}
            </div>
          </div>
        </div>
        <div class="field"><label>Base URL</label><input v-model="form.base_url" class="input" placeholder="兼容 OpenAI endpoint" /></div>
        <div class="field"><label>API Key</label><input v-model="form.api_key" class="input" type="password" placeholder="编辑时留空会保留旧密钥" /></div>
        <div v-if="selectedPreset?.credential_hint || selectedPreset?.docs_url" class="alert info">
          <span v-if="selectedPreset?.credential_hint">{{ selectedPreset.credential_hint }}</span>
          <span v-else>可参考供应商文档完成 API Key 与模型配置。</span>
          <span v-if="selectedPreset?.docs_url" class="mono-small"> · {{ selectedPreset.docs_url }}</span>
        </div>
        <div class="toolbar">
          <button class="btn primary" :disabled="!form.name || saving" @click="save">
            {{ saving ? '保存中...' : '保存 API' }}
          </button>
          <button class="btn" @click="reset">重置</button>
        </div>
      </div>
    </Panel>
  </div>
</template>

<style scoped>
.model-picker {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 8px;
  align-items: center;
}

.model-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  white-space: nowrap;
}

.field-hint {
  min-height: 18px;
  color: var(--color-muted);
  font-size: 12px;
  line-height: 1.5;
}

.field-hint.error {
  color: var(--color-error);
}

.sync-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 14px 16px;
  margin-bottom: 14px;
  border: 1px solid var(--color-border);
  background: #ffffff;
}

.sync-password {
  display: grid;
  gap: 12px;
  padding: 14px 16px;
  margin: -6px 0 14px;
  border: 1px solid var(--color-border-strong);
  background: #ffffff;
}

@media (max-width: 1100px) {
  .model-picker {
    grid-template-columns: 1fr;
  }
}
</style>
