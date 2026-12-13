import { describe, expect, test } from 'vitest'
import { decodeAnswer, decodeDocuments } from '../../frontend/src/lib/copilot'

describe('copilot response boundaries', () => {
  test('preserves explicit offline mode and no-external-call metadata', () => {
    const response = decodeAnswer({ answer: 'Retrieved excerpt fixture', mode: 'offline_retrieval', status: 'retrieval_only', external_called: false, uncertainty: ['No generated conclusion'], citations: [] })
    expect(response.external_called).toBe(false)
    expect(response.mode).toBe('offline_retrieval')
  })
  test('rejects malformed or invented source structure', () => {
    expect(() => decodeAnswer({ answer: 'unverified' })).toThrow('Invalid copilot response')
    expect(() => decodeDocuments([{ title: 'missing identifiers' }])).toThrow('Invalid policy list')
  })
  test('keeps source markup as text for React rendering', () => {
    const answer = decodeAnswer({ answer: '<script>untrusted</script>', mode: 'offline_retrieval', status: 'retrieval_only', external_called: false, uncertainty: [], citations: [{ id: 'S1', title: 'Synthetic', version: 1, page: 1, section: null, excerpt: '<b>source text</b>', chunk_id: 'test' }] })
    expect(answer.citations[0].excerpt).toBe('<b>source text</b>')
  })
})
