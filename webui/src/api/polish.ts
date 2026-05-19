import { postText } from './modules'

export interface PolishRequest {
  text: string
  task_type?: string
  polish_type?: string
  execution_mode?: string
  topic?: string
  notes?: string
}

export interface PolishResponse {
  ok: boolean
  output: string
  error: string | null
}

export async function runPolish(req: PolishRequest): Promise<PolishResponse> {
  const resp = await postText('/api/polish/run', req)
  return {
    ok: resp.ok,
    output: resp.output,
    error: resp.error,
  }
}
