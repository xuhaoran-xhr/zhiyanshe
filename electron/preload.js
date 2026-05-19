// preload: 在渲染进程加载前安全注入后端连接信息。
//
// 注意时序: ipcRenderer.invoke 是异步的,直接把 await 后的结果挂到 window
// 会出现"前端代码先跑、window.paperlab 还没赋值"的竞态。
// 因此这里 expose 一个 ready Promise,前端 axios 客户端在第一次请求前 await。

const { contextBridge, ipcRenderer } = require('electron')

const readyPromise = ipcRenderer
  .invoke('paperlab:get-backend-info')
  .catch((err) => {
    console.error('[preload] get-backend-info failed:', err)
    return { backendUrl: '', isElectron: true, version: '0.0.0' }
  })

contextBridge.exposeInMainWorld('paperlabBridge', {
  /** 渲染进程在第一次请求前 await 一次,拿到 backendUrl */
  ready: () => readyPromise,
  openFile: (options) => ipcRenderer.invoke('paperlab:open-file', options || {}),
  saveFile: (options) => ipcRenderer.invoke('paperlab:save-file', options || {}),
  windowControl: (action) => ipcRenderer.invoke('paperlab:window-control', action),
  onWindowState: (callback) => {
    const listener = (_event, state) => callback(state || {})
    ipcRenderer.on('paperlab:window-state', listener)
    return () => ipcRenderer.removeListener('paperlab:window-state', listener)
  },
})
