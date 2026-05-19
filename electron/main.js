// ============================================================
// 纸研社 Electron 主进程
//   - dev:   PAPERLAB_DEV=1 时,假设外部已经跑了 Vite (5173) + 后端 (7621)
//   - 生产:  自己 spawn Python 后端,等 ready 信号后加载 webui/dist/index.html
// ============================================================

const path = require('node:path')
const fs = require('node:fs')
const { spawn } = require('node:child_process')
const { app, BrowserWindow, shell, ipcMain, dialog } = require('electron')

const PROJECT_ROOT = path.resolve(__dirname, '..')
const IS_DEV = process.env.PAPERLAB_DEV === '1'
const IS_PACKAGED = app.isPackaged

let mainWindow = null
let backendProcess = null
let backendInfo = null // { host, port }
let backendReadyResolver = null
const backendReadyPromise = new Promise((resolve) => {
  backendReadyResolver = resolve
})

// ---------------- 启动 Python 后端 ----------------
function spawnBackend() {
  if (IS_DEV) {
    // dev 模式:外部已经手动跑了 `python -m backend.server --port 7621`
    // 这里直接认为后端在 7621
    backendInfo = { host: '127.0.0.1', port: 7621 }
    backendReadyResolver()
    console.log('[backend] dev mode, assume http://127.0.0.1:7621')
    return
  }

  const backendExe = resolveBackendExecutable()
  const useBundledBackend = backendExe && fs.existsSync(backendExe)
  const command = useBundledBackend ? backendExe : (process.platform === 'win32' ? 'python' : 'python3')
  const args = useBundledBackend ? ['--port', '0'] : ['-m', 'backend.server', '--port', '0']
  const cwd = useBundledBackend ? path.dirname(command) : PROJECT_ROOT

  console.log(`[backend] spawning: ${command} ${args.join(' ')}`)

  backendProcess = spawn(command, args, {
    cwd,
    env: { ...process.env, PYTHONUTF8: '1', PYTHONIOENCODING: 'utf-8' },
    stdio: ['ignore', 'pipe', 'pipe'],
    windowsHide: true,
  })

  let stdoutBuffer = ''
  backendProcess.stdout.on('data', (chunk) => {
    const text = chunk.toString('utf-8')
    stdoutBuffer += text
    process.stdout.write(`[py] ${text}`)

    // 找 ready 信号: {"event":"backend_ready","host":...,"port":...}
    const lines = stdoutBuffer.split('\n')
    stdoutBuffer = lines.pop() // 保留可能不完整的最后一行
    for (const line of lines) {
      const trimmed = line.trim()
      if (!trimmed.startsWith('{')) continue
      try {
        const msg = JSON.parse(trimmed)
        if (msg.event === 'backend_ready') {
          backendInfo = { host: msg.host, port: msg.port }
          console.log(`[backend] ready on http://${msg.host}:${msg.port}`)
          backendReadyResolver()
        }
      } catch {
        /* ignore non-json line */
      }
    }
  })

  backendProcess.stderr.on('data', (chunk) => {
    process.stderr.write(`[py-err] ${chunk.toString('utf-8')}`)
  })

  backendProcess.on('exit', (code) => {
    console.log(`[backend] exited (code=${code})`)
    backendProcess = null
    if (mainWindow && !mainWindow.isDestroyed()) {
      mainWindow.webContents.send('paperlab:backend-exited', code)
    }
  })
}

function resolveBackendExecutable() {
  const exeName = process.platform === 'win32' ? 'paperlab-backend.exe' : 'paperlab-backend'
  const candidates = IS_PACKAGED
    ? [
        path.join(process.resourcesPath, 'backend', exeName),
        path.join(path.dirname(process.execPath), 'resources', 'backend', exeName),
      ]
    : [
        path.join(PROJECT_ROOT, 'dist', exeName),
        path.join(PROJECT_ROOT, 'backend-dist', exeName),
      ]
  return candidates.find((candidate) => fs.existsSync(candidate)) || candidates[0]
}

function resolveWebDistIndex() {
  const candidates = IS_PACKAGED
    ? [
        path.join(process.resourcesPath, 'webui', 'dist', 'index.html'),
        path.join(path.dirname(process.execPath), 'resources', 'webui', 'dist', 'index.html'),
      ]
    : [
        path.join(PROJECT_ROOT, 'webui', 'dist', 'index.html'),
      ]
  return candidates.find((candidate) => fs.existsSync(candidate)) || candidates[0]
}

function killBackend() {
  if (!backendProcess) return
  try {
    backendProcess.kill()
  } catch (err) {
    console.error('[backend] kill failed:', err)
  }
  backendProcess = null
}

// ---------------- 创建窗口 ----------------
async function createMainWindow() {
  await backendReadyPromise

  mainWindow = new BrowserWindow({
    width: 1280,
    height: 820,
    minWidth: 960,
    minHeight: 600,
    frame: false,
    backgroundColor: '#ffffff',
    title: '纸研社',
    autoHideMenuBar: true,
    icon: path.join(PROJECT_ROOT, 'logo.ico'),
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: false,
    },
  })

  mainWindow.webContents.setWindowOpenHandler(({ url }) => {
    shell.openExternal(url)
    return { action: 'deny' }
  })

  if (IS_DEV) {
    await mainWindow.loadURL('http://localhost:5173')
    mainWindow.webContents.openDevTools({ mode: 'detach' })
  } else {
    await mainWindow.loadFile(resolveWebDistIndex())
  }
}

// ---------------- IPC: preload 询问后端 URL ----------------
ipcMain.handle('paperlab:get-backend-info', async () => {
  await backendReadyPromise
  return {
    backendUrl: `http://${backendInfo.host}:${backendInfo.port}`,
    isElectron: true,
    version: app.getVersion(),
  }
})

ipcMain.handle('paperlab:open-file', async (_event, options = {}) => {
  const result = await dialog.showOpenDialog(mainWindow, {
    properties: ['openFile'],
    filters: options.filters || [{ name: 'All Files', extensions: ['*'] }],
  })

  mainWindow.on('maximize', () => {
    mainWindow.webContents.send('paperlab:window-state', { maximized: true })
  })

  mainWindow.on('unmaximize', () => {
    mainWindow.webContents.send('paperlab:window-state', { maximized: false })
  })
  return result.canceled ? '' : result.filePaths[0]
})

ipcMain.handle('paperlab:save-file', async (_event, options = {}) => {
  const result = await dialog.showSaveDialog(mainWindow, {
    defaultPath: options.defaultPath || 'paperlab_backup.json',
    filters: options.filters || [{ name: 'JSON', extensions: ['json'] }],
  })
  return result.canceled ? '' : result.filePath
})

ipcMain.handle('paperlab:window-control', async (_event, action) => {
  if (!mainWindow || mainWindow.isDestroyed()) return { ok: false }
  if (action === 'minimize') {
    mainWindow.minimize()
  } else if (action === 'toggle-maximize') {
    if (mainWindow.isMaximized()) mainWindow.unmaximize()
    else mainWindow.maximize()
  } else if (action === 'close') {
    mainWindow.close()
  }
  return { ok: true, maximized: mainWindow.isMaximized() }
})

// ---------------- 生命周期 ----------------
app.whenReady().then(() => {
  spawnBackend()
  createMainWindow()

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) createMainWindow()
  })
})

app.on('window-all-closed', () => {
  killBackend()
  if (process.platform !== 'darwin') app.quit()
})

app.on('before-quit', killBackend)
app.on('quit', killBackend)
