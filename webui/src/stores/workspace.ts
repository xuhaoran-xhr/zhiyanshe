import { defineStore } from 'pinia'
import { importLocalDocument, type DocumentBlock } from '@/api/files'

export interface CurrentDocument {
  path: string
  fileName: string
  text: string
  sourceType: string
  blocks: DocumentBlock[]
  highlightText: string
  highlightedAt: number
  loadedAt: number
}

interface WorkspaceState {
  currentDocument: CurrentDocument | null
  importing: boolean
  error: string
}

export const useWorkspaceStore = defineStore('workspace', {
  state: (): WorkspaceState => ({
    currentDocument: null,
    importing: false,
    error: '',
  }),

  getters: {
    hasCurrentDocument(state): boolean {
      return !!state.currentDocument?.text
    },
    currentFileName(state): string {
      return state.currentDocument?.fileName || ''
    },
  },

  actions: {
    async importCurrentDocument() {
      if (this.importing) return this.currentDocument
      this.importing = true
      this.error = ''
      try {
        const doc = await importLocalDocument()
        if (!doc) return this.currentDocument
        this.currentDocument = {
          path: doc.path,
          fileName: doc.fileName || doc.path.split(/[\\/]/).pop() || '当前论文',
          text: doc.text,
          sourceType: doc.sourceType,
          blocks: doc.blocks,
          highlightText: '',
          highlightedAt: 0,
          loadedAt: Date.now(),
        }
        return this.currentDocument
      } catch (err) {
        this.error = (err as Error).message
        throw err
      } finally {
        this.importing = false
      }
    },

    setCurrentDocument(doc: { path: string; fileName: string; text: string; sourceType?: string; blocks?: DocumentBlock[] }) {
      this.currentDocument = {
        path: doc.path,
        fileName: doc.fileName || doc.path.split(/[\\/]/).pop() || '当前论文',
        text: doc.text,
        sourceType: doc.sourceType || doc.path.split('.').pop()?.toLowerCase() || '',
        blocks: doc.blocks || [],
        highlightText: '',
        highlightedAt: 0,
        loadedAt: Date.now(),
      }
      this.error = ''
    },

    updateCurrentText(text: string) {
      if (!this.currentDocument) return
      this.currentDocument = {
        ...this.currentDocument,
        text,
        blocks: [],
        highlightText: '',
        highlightedAt: 0,
        loadedAt: Date.now(),
      }
    },

    applyTextReplacement(before: string, after: string): boolean {
      if (!this.currentDocument) return false
      const source = String(before || '')
      const replacement = String(after || '')
      if (!source || !replacement) return false
      const index = this.currentDocument.text.indexOf(source)
      if (index < 0) return false
      const text = `${this.currentDocument.text.slice(0, index)}${replacement}${this.currentDocument.text.slice(index + source.length)}`
      this.currentDocument = {
        ...this.currentDocument,
        text,
        blocks: [],
        highlightText: replacement,
        highlightedAt: Date.now(),
        loadedAt: Date.now(),
      }
      return true
    },

    markHighlight(text: string) {
      if (!this.currentDocument) return
      this.currentDocument = {
        ...this.currentDocument,
        highlightText: text,
        highlightedAt: Date.now(),
      }
    },
  },
})
