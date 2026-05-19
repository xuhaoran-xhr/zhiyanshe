import { postText } from './modules'

const documentFilters = [
  { name: 'Documents', extensions: ['docx', 'txt', 'md', 'markdown', 'tex', 'pdf'] },
  { name: 'All Files', extensions: ['*'] },
]

const exportFilters = [
  { name: 'Word', extensions: ['docx'] },
  { name: 'Text', extensions: ['txt'] },
  { name: 'LaTeX', extensions: ['tex'] },
  { name: 'PDF', extensions: ['pdf'] },
]

export interface DocumentParagraphBlock {
  type: 'paragraph'
  text: string
  style_name?: string
  style_id?: string
  outline_level?: number
  font_size_pt?: number
  bold_ratio?: number
  alignment?: string
  is_toc_like?: boolean
}

export interface DocumentTableBlock {
  type: 'table'
  caption?: string
  rows: string[][]
  has_header?: boolean
  table_style?: string
  cell_alignments?: string[][]
  merged_cells?: Array<{ row: number; col: number; rowspan: number; colspan: number }>
}

export type DocumentBlock = DocumentParagraphBlock | DocumentTableBlock

export interface ImportedDocument {
  text: string
  fileName: string
  path: string
  sourceType: string
  blocks: DocumentBlock[]
}

export async function importLocalDocument(): Promise<ImportedDocument | null> {
  const path = await window.paperlabBridge?.openFile?.({ filters: documentFilters })
  if (!path) return null
  const resp = await postText('/api/documents/import', { path })
  if (!resp.ok) throw new Error(resp.error || '导入失败')
  const data = resp.data || {}
  return {
    text: String(data.text || resp.output || ''),
    fileName: String(data.file_name || path.split(/[\\/]/).pop() || ''),
    path: String(data.source_path || path),
    sourceType: String(data.source_type || path.split('.').pop() || '').toLowerCase(),
    blocks: Array.isArray(data.blocks) ? data.blocks as DocumentBlock[] : [],
  }
}

export async function exportLocalDocument(text: string, title = 'paperlab_export'): Promise<string | null> {
  const path = await window.paperlabBridge?.saveFile?.({
    defaultPath: `${title || 'paperlab_export'}.docx`,
    filters: exportFilters,
  })
  if (!path) return null
  const ext = path.split('.').pop()?.toLowerCase() || 'docx'
  const format = ext === 'tex' ? 'latex' : ext
  const resp = await postText('/api/documents/export', { text, path, title, format })
  if (!resp.ok) throw new Error(resp.error || '导出失败')
  return path
}
