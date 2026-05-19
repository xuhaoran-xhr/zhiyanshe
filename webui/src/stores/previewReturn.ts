import { defineStore } from 'pinia'

interface PreviewReturnState {
  active: boolean
  targetPath: string
  sourceName: string
  selectedText: string
  scrollY: number
  startedAt: number
}

export const usePreviewReturnStore = defineStore('previewReturn', {
  state: (): PreviewReturnState => ({
    active: false,
    targetPath: '',
    sourceName: '',
    selectedText: '',
    scrollY: 0,
    startedAt: 0,
  }),

  actions: {
    activate(payload: { targetPath: string; sourceName: string; selectedText: string; scrollY?: number }) {
      this.active = true
      this.targetPath = payload.targetPath
      this.sourceName = payload.sourceName
      this.selectedText = payload.selectedText
      this.scrollY = Math.max(0, Number(payload.scrollY || 0))
      this.startedAt = Date.now()
    },

    setScrollY(value: number) {
      this.scrollY = Math.max(0, Number(value || 0))
    },

    clear() {
      this.active = false
      this.targetPath = ''
      this.sourceName = ''
      this.selectedText = ''
      this.scrollY = 0
      this.startedAt = 0
    },
  },
})
