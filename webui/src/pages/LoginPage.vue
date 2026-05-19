<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()

const form = reactive({
  username: '',
  password: '',
  confirmPassword: '',
  remember: true,
})
const message = ref('')
const submitted = ref(false)
const screen = ref<HTMLElement | null>(null)
const card = ref<HTMLElement | null>(null)
const inkCanvas = ref<HTMLCanvasElement | null>(null)

let inkCtx: CanvasRenderingContext2D | null = null
let inkAnimation = 0
let lastInkPoint: { x: number; y: number; t: number } | null = null
const inkSegments: Array<{ x1: number; y1: number; x2: number; y2: number; t: number; width: number }> = []

const isRegister = computed(() => route.path === '/auth/register')
const cardSubtitle = computed(() =>
  isRegister.value ? '— 创建你的纸研社账号 —' : '— 登录后继续你的学术写作 —',
)
const submitText = computed(() => {
  if (auth.loading) return isRegister.value ? 'CREATING…' : 'CONNECTING…'
  return isRegister.value ? 'CREATE ACCOUNT →' : 'SIGN IN →'
})

watch(isRegister, () => {
  message.value = ''
  submitted.value = false
  auth.error = ''
  form.confirmPassword = ''
})

function resetMagnet() {
  card.value?.style.setProperty('--card-x', '0px')
  card.value?.style.setProperty('--card-y', '0px')
  card.value?.style.setProperty('--card-rotate', '-0.8deg')
  lastInkPoint = null
}

function resizeInkCanvas() {
  const canvas = inkCanvas.value
  if (!canvas) return
  const dpr = window.devicePixelRatio || 1
  canvas.width = Math.ceil(window.innerWidth * dpr)
  canvas.height = Math.ceil(window.innerHeight * dpr)
  canvas.style.width = `${window.innerWidth}px`
  canvas.style.height = `${window.innerHeight}px`
  inkCtx = canvas.getContext('2d')
  if (inkCtx) inkCtx.setTransform(dpr, 0, 0, dpr, 0, 0)
}

function drawInk() {
  const ctx = inkCtx
  if (!ctx) return
  const now = performance.now()
  ctx.clearRect(0, 0, window.innerWidth, window.innerHeight)

  for (let i = inkSegments.length - 1; i >= 0; i -= 1) {
    const segment = inkSegments[i]
    const age = now - segment.t
    if (age > 620) {
      inkSegments.splice(i, 1)
      continue
    }
    const alpha = Math.max(0, 1 - age / 620)
    ctx.save()
    ctx.globalAlpha = alpha * 0.72
    ctx.strokeStyle = '#c8283a'
    ctx.lineWidth = segment.width
    ctx.lineCap = 'round'
    ctx.lineJoin = 'round'
    ctx.beginPath()
    ctx.moveTo(segment.x1, segment.y1)
    const mx = (segment.x1 + segment.x2) / 2
    const my = (segment.y1 + segment.y2) / 2
    ctx.quadraticCurveTo(mx, my, segment.x2, segment.y2)
    ctx.stroke()
    ctx.restore()
  }

  inkAnimation = window.requestAnimationFrame(drawInk)
}

function addInkStroke(event: MouseEvent) {
  const now = performance.now()
  const current = { x: event.clientX, y: event.clientY, t: now }
  const previous = lastInkPoint
  lastInkPoint = current
  if (!previous) return

  const distance = Math.hypot(current.x - previous.x, current.y - previous.y)
  if (distance < 2 || distance > 160) return
  const speed = distance / Math.max(12, current.t - previous.t)
  inkSegments.push({
    x1: previous.x,
    y1: previous.y,
    x2: current.x,
    y2: current.y,
    t: now,
    width: Math.max(2.2, Math.min(5.2, 4.2 - speed * 0.35)),
  })
  if (inkSegments.length > 90) inkSegments.splice(0, inkSegments.length - 90)
}

function handlePointerMove(event: MouseEvent) {
  const root = screen.value
  if (!root) return

  root.style.setProperty('--mouse-x', `${event.clientX}px`)
  root.style.setProperty('--mouse-y', `${event.clientY}px`)
  addInkStroke(event)

  const el = card.value
  if (!el) return
  const rect = el.getBoundingClientRect()
  const centerX = rect.left + rect.width / 2
  const centerY = rect.top + rect.height / 2
  const dx = event.clientX - centerX
  const dy = event.clientY - centerY
  const distance = Math.hypot(dx, dy)

  if (distance > 520) {
    resetMagnet()
    return
  }

  const pull = 1 - distance / 520
  const x = Math.max(-18, Math.min(18, dx * 0.045 * pull))
  const y = Math.max(-14, Math.min(14, dy * 0.04 * pull))
  const rotate = Math.max(-2.4, Math.min(1.2, -0.8 + dx * 0.004 * pull))
  el.style.setProperty('--card-x', `${x}px`)
  el.style.setProperty('--card-y', `${y}px`)
  el.style.setProperty('--card-rotate', `${rotate}deg`)
}

onMounted(() => {
  resizeInkCanvas()
  inkAnimation = window.requestAnimationFrame(drawInk)
  window.addEventListener('mousemove', handlePointerMove, { passive: true })
  window.addEventListener('mouseleave', resetMagnet)
  window.addEventListener('resize', resizeInkCanvas)
})

onBeforeUnmount(() => {
  if (inkAnimation) window.cancelAnimationFrame(inkAnimation)
  window.removeEventListener('mousemove', handlePointerMove)
  window.removeEventListener('mouseleave', resetMagnet)
  window.removeEventListener('resize', resizeInkCanvas)
  inkSegments.length = 0
})

async function submit() {
  message.value = ''
  submitted.value = true
  const username = form.username.trim()
  if (isRegister.value) {
    if (!/^[\w\u4e00-\u9fff]{3,32}$/u.test(username)) {
      message.value = '用户名需为 3-32 位，支持字母、数字、下划线和中文'
      return
    }
    if (form.password.length < 8) {
      message.value = '密码至少 8 位'
      return
    }
    if (form.password !== form.confirmPassword) {
      message.value = '两次输入的密码不一致'
      return
    }
  }
  try {
    if (isRegister.value) {
      await auth.register(username, form.password)
    } else {
      await auth.login(username, form.password, form.remember)
    }
    const next = typeof route.query.next === 'string' ? route.query.next : '/'
    await router.replace(next || '/')
  } catch (err) {
    message.value = (err as Error).message
  }
}
</script>

<template>
  <main ref="screen" class="login-screen">
    <canvas ref="inkCanvas" class="ink-canvas" aria-hidden="true"></canvas>
    <div class="highlighter" aria-hidden="true"></div>

    <!-- ============ 论文背景 ============ -->
    <article class="paper" aria-hidden="true">
      <h1 class="paper-title">
        纸研社：本地优先的<br />
        学术写作辅助框架
      </h1>

      <section class="abstract">
        <p>
          PaperLab 以本地工作台为核心，处理论文润色、改写、纠错与模型路由。系统优先保护文稿隐私，
          并在长文本任务中保留清晰的过程反馈。
        </p>
      </section>

      <h2>1　引言</h2>
      <p>
        学术写作工具需要稳定、克制并可复用。纸研社将文本处理、模型配置和历史记录组织在同一桌面应用中，
        让研究者在自己的设备上完成主要工作。
      </p>

      <h2>2　工作流</h2>
      <p>
        用户导入论文后，可在写作、降 AI、降重、润色和纠错之间切换。每次模型调用都会记录状态，
        完成后可复制、导出或应用回当前工作台。
      </p>

      <pre class="code-block">算法 检索增强润色(x, D):
  ctx ← 检索(x, D, k=5)
  y   ← LLM.生成(提示词(x, ctx))
  返回 验证(y, x)</pre>
    </article>

    <!-- 红笔旁批 -->
    <div class="annot tilt-l" style="top: 15%; right: 8%">GOOD ✓</div>
    <div class="annot small tilt-r" style="top: 34%; left: 7%">REWRITE →</div>
    <div class="annot small tilt-r" style="bottom: 17%; left: 7%">LOCAL FIRST</div>

    <!-- 红圈标注 -->
    <div class="red-circle-mark" style="top: 15%; right: 20%; width: 90px; height: 32px"></div>
    <!-- ============ 登录卡片 ============ -->
    <form ref="card" class="card" @submit.prevent="submit">
      <div class="card-callout card-callout--left">SIGN HERE ↙</div>
      <div class="card-callout card-callout--right">↗ LOCAL FIRST</div>
      <h2 class="card__title">纸研社</h2>

      <Transition name="card-mode" mode="out-in">
        <div :key="isRegister ? 'register' : 'login'" class="card__mode">
          <p class="card__sub">{{ cardSubtitle }}</p>

          <label>
            <span>USERNAME</span>
            <input v-model="form.username" autocomplete="username" required placeholder="your_handle" />
          </label>

          <label>
            <span>PASSWORD</span>
            <input
              v-model="form.password"
              type="password"
              :autocomplete="isRegister ? 'new-password' : 'current-password'"
              required
              placeholder="••••••••"
            />
          </label>

          <label v-if="isRegister">
            <span>CONFIRM</span>
            <input
              v-model="form.confirmPassword"
              type="password"
              autocomplete="new-password"
              required
              placeholder="repeat password"
            />
          </label>

          <label v-else class="card__check">
            <input v-model="form.remember" type="checkbox" />
            <span>记住登录状态</span>
          </label>

          <Transition name="message-reveal">
            <div
              v-if="message || (submitted && auth.error)"
              :key="message || auth.error"
              class="card__msg"
              :class="{ error: !!message || !!auth.error }"
            >
              {{ message || auth.error }}
            </div>
          </Transition>

          <button class="card__submit" type="submit" :disabled="auth.loading">
            {{ submitText }}
          </button>

          <div class="card__footer">
            <RouterLink v-if="isRegister" to="/auth/login">已有账号? 去登录 →</RouterLink>
            <RouterLink v-else to="/auth/register">没账号? 去注册 →</RouterLink>
            <span class="card__ver">v1.0</span>
          </div>
        </div>
      </Transition>

      <div class="card__server">AUTH&nbsp;·&nbsp;PaperLab Cloud</div>
    </form>

  </main>
</template>

<style scoped>
.login-screen {
  --paper: #fbfaf6;
  --paper-soft: #f4f2eb;
  --ink: #111111;
  --ink-soft: #5f5f5f;
  --line: rgba(0, 0, 0, 0.18);
  --red: #c8283a;
  --mouse-x: 50vw;
  --mouse-y: 50vh;

  position: relative;
  min-height: 100vh;
  background:
    radial-gradient(circle at 18% 18%, rgba(200, 40, 58, 0.06), transparent 25%),
    linear-gradient(180deg, #ffffff 0%, var(--paper) 100%);
  font-family: var(--font-sans);
  color: var(--ink);
  overflow: hidden;
  cursor: default;
}

.login-screen::before {
  content: '';
  position: absolute;
  inset: 0;
  background:
    radial-gradient(rgba(0, 0, 0, 0.045) 0.7px, transparent 0.8px),
    linear-gradient(90deg, rgba(0, 0, 0, 0.025) 1px, transparent 1px),
    linear-gradient(0deg, rgba(0, 0, 0, 0.02) 1px, transparent 1px);
  background-size: 18px 18px, 32px 32px, 32px 32px;
  pointer-events: none;
  z-index: 1;
  opacity: 0.62;
}

.ink-canvas {
  position: fixed;
  inset: 0;
  z-index: 7;
  pointer-events: none;
  mix-blend-mode: multiply;
}

.highlighter {
  position: fixed;
  left: 0;
  top: 0;
  width: 240px;
  height: 240px;
  transform: translate(calc(var(--mouse-x) - 120px), calc(var(--mouse-y) - 120px));
  background: radial-gradient(circle, rgba(200, 40, 58, 0.08), rgba(200, 40, 58, 0.025) 42%, transparent 68%);
  mix-blend-mode: multiply;
  pointer-events: none;
  z-index: 5;
  transition: transform 0.12s ease-out;
}

/* ============ 论文版式 ============ */
.paper {
  position: absolute;
  inset: 0;
  padding: 56px 72px 80px;
  column-count: 2;
  column-gap: 56px;
  font-size: 11.5pt;
  line-height: 1.55;
  overflow: hidden;
  z-index: 2;
  color: rgba(0, 0, 0, 0.34);
  user-select: none;
}

.paper-title {
  font-family: var(--font-display);
  column-span: all;
  text-align: center;
  font-size: 22pt;
  font-weight: 700;
  line-height: 1.25;
  letter-spacing: 0.3px;
  margin-bottom: 24px;
}

.abstract {
  column-span: all;
  max-width: 760px;
  margin: 0 auto 22px;
  font-size: 10.5pt;
  line-height: 1.5;
}

.paper h2 {
  font-size: 12.5pt;
  font-weight: 700;
  margin: 14px 0 6px;
}

.paper p {
  text-align: justify;
  text-indent: 1.4em;
  margin-bottom: 6px;
  hyphens: auto;
}

.abstract p {
  text-indent: 0;
}

.equation {
  display: block;
  text-align: center;
  margin: 10px 0;
  font-style: italic;
  font-size: 12pt;
}

.eq-label {
  float: right;
  font-style: normal;
  font-size: 10pt;
  color: var(--ink-soft);
}

.code-block {
  font-family: 'JetBrains Mono', monospace;
  font-size: 9pt;
  background: rgba(0, 0, 0, 0.025);
  padding: 6px 10px;
  border-left: 1px solid rgba(0, 0, 0, 0.22);
  margin: 8px 0;
  line-height: 1.4;
  white-space: pre;
  overflow: hidden;
}

/* ============ 论文中红笔标记 ============ */
.red-wave {
  text-decoration: underline wavy var(--red);
  text-decoration-thickness: 1.2px;
  text-underline-offset: 3px;
}
.red-strike {
  text-decoration: line-through;
  text-decoration-color: var(--red);
  text-decoration-thickness: 1.4px;
  color: #888;
}
.red-circle {
  display: inline-block;
  border: 1.5px solid var(--red);
  border-radius: 50% 48% 52% 50% / 50% 52% 48% 50%;
  padding: 0 6px;
  transform: rotate(-2deg);
  color: var(--ink);
}

/* ============ 红笔旁批 ============ */
.annot {
  position: absolute;
  color: var(--red);
  font-family: "KaiTi", "STKaiti", "Microsoft YaHei", cursive;
  font-weight: 600;
  font-size: 21pt;
  pointer-events: none;
  z-index: 6;
  opacity: 0.84;
}
.annot.small { font-size: 17pt; }
.annot.tilt-l { transform: rotate(-4deg); }
.annot.tilt-r { transform: rotate(3deg); }

.red-circle-mark {
  position: absolute;
  border: 1.5px solid var(--red);
  border-radius: 50% 60% 45% 55% / 55% 45% 60% 50%;
  pointer-events: none;
  z-index: 6;
  transform: rotate(-3deg);
}

.red-circle-mark.large {
  border-width: 2px;
  opacity: 0.82;
  transform: rotate(5deg);
}

/* ============ 登录卡片 ============ */
.card {
  --card-x: 0px;
  --card-y: 0px;
  --card-rotate: -0.8deg;

  position: absolute;
  top: 50%;
  left: 50%;
  width: 380px;
  max-width: calc(100% - 32px);
  padding: 36px 32px 28px;
  background:
    linear-gradient(180deg, rgba(255, 255, 255, 0.97), rgba(251, 250, 246, 0.97)),
    #ffffff;
  border: 2px solid var(--ink);
  box-shadow:
    8px 8px 0 rgba(17, 17, 17, 0.1),
    0 24px 54px -38px rgba(0, 0, 0, 0.42);
  z-index: 10;
  display: flex;
  flex-direction: column;
  gap: 0;
  transform: translate(calc(-50% + var(--card-x)), calc(-50% + var(--card-y))) rotate(var(--card-rotate));
  transition:
    border-color 0.25s ease,
    box-shadow 0.25s ease,
    transform 0.18s cubic-bezier(0.2, 0.8, 0.2, 1);
}

.card::before {
  content: 'REVIEW · IN REVIEW';
  position: absolute;
  top: -12px;
  left: 22px;
  background: #111111;
  color: #fff;
  font-family: 'JetBrains Mono', monospace;
  font-size: 8.5pt;
  font-weight: 700;
  padding: 3px 10px;
  letter-spacing: 1.5px;
}

.card::after {
  content: '';
  position: absolute;
  top: 14px;
  right: 14px;
  width: 42px;
  height: 12px;
  border-top: 2px solid var(--red);
  border-bottom: 2px solid var(--red);
  transform: rotate(2deg);
  opacity: 0.78;
}

.card:focus-within {
  border-color: #000000;
  box-shadow:
    10px 10px 0 rgba(17, 17, 17, 0.16),
    0 28px 58px -36px rgba(0, 0, 0, 0.48);
}

.card-callout {
  position: absolute;
  color: var(--red);
  font-family: "KaiTi", "STKaiti", "Microsoft YaHei", cursive;
  font-size: 19px;
  font-weight: 700;
  pointer-events: none;
  text-shadow: 0 1px 0 #fff;
}

.card-callout--left {
  left: -78px;
  top: 52%;
  transform: rotate(-8deg);
}

.card-callout--right {
  right: -82px;
  top: 21px;
  transform: rotate(8deg);
}

.card__title {
  font-family: var(--font-display);
  font-size: 34px;
  font-weight: 900;
  color: var(--ink);
  text-align: center;
  line-height: 1.1;
  margin: 0 0 4px;
  letter-spacing: 0;
}

.card__sub {
  text-align: center;
  font-size: 13px;
  color: #3d3d3d;
  margin: 0 0 20px;
  padding-bottom: 16px;
  border-bottom: 1px solid rgba(0, 0, 0, 0.28);
}

.card__mode {
  display: flex;
  flex-direction: column;
}

.card-mode-enter-active,
.card-mode-leave-active {
  transition:
    opacity 0.28s ease,
    transform 0.28s cubic-bezier(0.2, 0.8, 0.2, 1),
    filter 0.28s ease;
}

.card-mode-enter-from {
  opacity: 0;
  transform: translateY(10px);
  filter: blur(1px);
}

.card-mode-leave-to {
  opacity: 0;
  transform: translateY(-8px);
  filter: blur(1px);
}

.card-mode-enter-to,
.card-mode-leave-from {
  opacity: 1;
  transform: translateY(0) rotate(0);
  filter: blur(0);
}

.message-reveal-enter-active,
.message-reveal-leave-active {
  overflow: hidden;
  transition:
    max-height 0.42s cubic-bezier(0.16, 1, 0.3, 1),
    opacity 0.26s ease,
    margin-top 0.42s cubic-bezier(0.16, 1, 0.3, 1),
    padding-top 0.42s cubic-bezier(0.16, 1, 0.3, 1),
    padding-bottom 0.42s cubic-bezier(0.16, 1, 0.3, 1),
    border-width 0.42s cubic-bezier(0.16, 1, 0.3, 1),
    transform 0.42s cubic-bezier(0.16, 1, 0.3, 1);
  will-change: max-height, opacity, margin, padding, transform;
}

.message-reveal-enter-from,
.message-reveal-leave-to {
  max-height: 0;
  opacity: 0;
  margin-top: 0;
  padding-top: 0;
  padding-bottom: 0;
  border-width: 0;
  transform: translateY(-6px);
}

.message-reveal-enter-to,
.message-reveal-leave-from {
  max-height: 96px;
  opacity: 1;
  margin-top: 14px;
  padding-top: 8px;
  padding-bottom: 8px;
  border-width: 1px;
  transform: translateY(0);
}

.card label {
  display: block;
  margin-top: 12px;
  font-family: 'JetBrains Mono', monospace;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 1.3px;
  text-transform: uppercase;
  color: #111111;
}

.card label > span {
  display: block;
  margin-bottom: 4px;
}

.card input:not([type='checkbox']) {
  width: 100%;
  height: 40px;
  padding: 0 10px;
  border: 1.5px solid #111111;
  background: #ffffff;
  font-family: 'JetBrains Mono', monospace;
  font-size: 13px;
  color: var(--ink);
  transition: border-color 0.2s, background 0.2s, box-shadow 0.2s;
}

.card input:focus {
  outline: none;
  border-color: #000000;
  background: #ffffff;
  box-shadow: inset 3px 0 0 #111111;
}

.card input::placeholder {
  color: #b5b5b5;
  font-style: normal;
}

.card__check {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 18px 0 4px;
  font-family: var(--font-sans);
  font-size: 13px;
  font-weight: 400;
  letter-spacing: 0;
  text-transform: none;
  color: #202020;
  cursor: pointer;
}

.card__check input[type='checkbox'] {
  width: 16px;
  height: 16px;
  accent-color: #111111;
  cursor: pointer;
  flex-shrink: 0;
}

.card__msg {
  margin-top: 14px;
  padding: 8px 10px;
  border: 1px solid rgba(0, 0, 0, 0.26);
  background: #ffffff;
  font-family: 'JetBrains Mono', monospace;
  font-size: 12px;
  color: var(--ink);
  line-height: 1.45;
  transform-origin: top center;
}

.card__msg.error {
  border-color: rgba(200, 40, 58, 0.38);
  background: rgba(200, 40, 58, 0.06);
  color: var(--red);
}

.card__submit {
  width: 100%;
  margin-top: 16px;
  padding: 13px;
  background: #111111;
  color: #fff;
  border: 1px solid #111111;
  font-family: 'JetBrains Mono', monospace;
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 2px;
  cursor: pointer;
  transition: background 0.2s, border-color 0.2s, transform 0.2s;
}

.card__submit:hover:not(:disabled) {
  background: #000000;
  border-color: #000000;
  transform: translateY(-1px);
}

.card__submit:active:not(:disabled) {
  background: #2a2a2a;
  transform: translateY(0);
}

.card__submit:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.card__footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 16px;
  font-size: 13px;
  color: var(--ink-soft);
}

.card__footer a {
  color: #111111;
  text-decoration: none;
  border-bottom: 1px solid rgba(200, 40, 58, 0.72);
  padding-bottom: 1px;
  transition: color 0.2s;
}

.card__footer a:hover {
  color: #7a1825;
}

.card__ver {
  font-family: 'JetBrains Mono', monospace;
  font-size: 9pt;
  border: 1px solid rgba(0, 0, 0, 0.32);
  padding: 1px 5px;
}

.card__server {
  margin-top: 10px;
  text-align: center;
  font-family: 'JetBrains Mono', monospace;
  font-size: 8.5pt;
  color: #4f4f4f;
  letter-spacing: 0.4px;
  border-top: 1px solid rgba(0, 0, 0, 0.28);
  padding-top: 8px;
}

/* ============ 响应式 ============ */
@media (max-width: 760px) {
  .paper {
    column-count: 1;
    padding: 40px 32px 70px;
    font-size: 10.5pt;
  }
  .paper-title { font-size: 17pt; }
  .annot { display: none; }
  .red-circle-mark { display: none; }
  .card { width: calc(100% - 40px); }
}

@media (prefers-reduced-motion: reduce) {
  .card { transition: none; }
  .ink-canvas { display: none; }
}
</style>
