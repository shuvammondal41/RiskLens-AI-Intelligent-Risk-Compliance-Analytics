import { apiFetch } from './auth'

export interface Citation { id: string; title: string; version: number; page: number; section: string | null; excerpt: string; chunk_id: string }
export interface CopilotAnswer { answer: string; mode: string; status: string; uncertainty: string[]; citations: Citation[]; external_called: boolean; external_request_attempted?: boolean; conversation_id?: string }
export interface PolicyDocument { id: string; title: string; version: number; status: string }
function record(value: unknown): value is Record<string, unknown> { return typeof value === 'object' && value !== null }
export function decodeAnswer(value: unknown): CopilotAnswer {
  if (!record(value) || typeof value.answer !== 'string' || typeof value.mode !== 'string' ||
      typeof value.status !== 'string' || typeof value.external_called !== 'boolean' ||
      !Array.isArray(value.uncertainty) || !value.uncertainty.every((item: unknown) => typeof item === 'string') ||
      !Array.isArray(value.citations) || !value.citations.every((item: unknown) => record(item) &&
        typeof item.id === 'string' && /^S[1-6]$/.test(item.id) && typeof item.title === 'string' &&
        typeof item.version === 'number' && Number.isSafeInteger(item.version) && item.version > 0 &&
        typeof item.page === 'number' && Number.isSafeInteger(item.page) && item.page > 0 && (item.section === null || typeof item.section === 'string') &&
        typeof item.excerpt === 'string' && item.excerpt.trim() && typeof item.chunk_id === 'string' && item.chunk_id.trim()) ||
      (['answered','retrieval_only'].includes(value.status) && !value.citations.length) ||
      new Set(value.citations.map(item => item.id)).size !== value.citations.length) throw new Error('Invalid copilot response.')
  return value as unknown as CopilotAnswer
}
export function decodeDocuments(value: unknown): PolicyDocument[] {
  if (!Array.isArray(value) || !value.every((item: unknown) => record(item) && typeof item.id === 'string' &&
      typeof item.title === 'string' && typeof item.version === 'number' && typeof item.status === 'string')) throw new Error('Invalid policy list.')
  return value as PolicyDocument[]
}
export async function askPolicy(question: string, task: string, document_ids: string[], allow_external: boolean, facts: string, conversation_id?: string): Promise<CopilotAnswer> {
  const response = await apiFetch('/api/v1/copilot/questions', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, task, document_ids, allow_external, facts, ...(conversation_id ? { conversation_id } : {}) }), signal: AbortSignal.timeout(90_000),
  })
  if (!response.ok) throw new Error(`Copilot request returned HTTP ${response.status}. Check access, document selection and provider configuration.`)
  return decodeAnswer(await response.json() as unknown)
}
