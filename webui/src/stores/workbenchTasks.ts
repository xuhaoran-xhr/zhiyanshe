import { defineStore } from 'pinia'

export interface WorkbenchPageState {
  input: string
  output: string
  mode: string
  analysis: any
  error: string
  loading: boolean
  jobId: string
  sourceName: string
  taskInputSnapshot: string
  extra: Record<string, any>
  hasDraft: boolean
  updatedAt: number
}

const createPageState = (): WorkbenchPageState => ({
  input: '',
  output: '',
  mode: '',
  analysis: null,
  error: '',
  loading: false,
  jobId: '',
  sourceName: '',
  taskInputSnapshot: '',
  extra: {},
  hasDraft: false,
  updatedAt: 0,
})

interface WorkbenchTasksState {
  pages: Record<string, WorkbenchPageState>
}

export const useWorkbenchTasksStore = defineStore('workbenchTasks', {
  state: (): WorkbenchTasksState => ({
    pages: {},
  }),

  actions: {
    ensurePage(pageId: string): WorkbenchPageState {
      if (!this.pages[pageId]) this.pages[pageId] = createPageState()
      return this.pages[pageId]
    },

    saveDraft(pageId: string, patch: Partial<WorkbenchPageState>) {
      const page = this.ensurePage(pageId)
      this.pages[pageId] = {
        ...page,
        ...patch,
        extra: patch.extra ? { ...page.extra, ...patch.extra } : page.extra,
        hasDraft: true,
        updatedAt: Date.now(),
      }
    },

    startTask(pageId: string, patch: Partial<WorkbenchPageState> & { input: string }) {
      const page = this.ensurePage(pageId)
      this.pages[pageId] = {
        ...page,
        ...patch,
        extra: patch.extra ? { ...page.extra, ...patch.extra } : page.extra,
        input: patch.input,
        output: patch.output ?? '',
        error: '',
        loading: true,
        taskInputSnapshot: patch.input,
        hasDraft: true,
        updatedAt: Date.now(),
      }
    },

    finishTask(pageId: string, patch: Partial<WorkbenchPageState>) {
      const page = this.ensurePage(pageId)
      this.pages[pageId] = {
        ...page,
        ...patch,
        extra: patch.extra ? { ...page.extra, ...patch.extra } : page.extra,
        loading: false,
        error: '',
        hasDraft: true,
        updatedAt: Date.now(),
      }
    },

    failTask(pageId: string, error: string) {
      const page = this.ensurePage(pageId)
      this.pages[pageId] = {
        ...page,
        loading: false,
        error,
        hasDraft: true,
        updatedAt: Date.now(),
      }
    },

    clearPage(pageId: string) {
      this.pages[pageId] = createPageState()
    },
  },
})
