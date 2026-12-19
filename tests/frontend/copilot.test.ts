import { describe, expect, test } from 'vitest'
import { decodeAnswer, decodeDocuments } from '../../frontend/src/lib/copilot'

describe('copilot response boundaries', () => {
  test('preserves explicit offline mode and no-external-call metadata', () => {
    const response = decodeAnswer({ answer: 'Retrieved excerpt fixture', mode: 'offline_retrieval', status: 'retrieval_only', external_called: false, uncertainty: ['No generated conclusion'], citations: [{ id: 'S1', title: 'Synthetic', version: 1, page: 1, section: null, excerpt: 'Retrieved excerpt fixture', chunk_id: 'a' }] })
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

describe('citation integrity', () => {
  const source = { id: 'S1', title: 'Policy', version: 1, page: 1, section: null, excerpt: 'Check approvals', chunk_id: 'a' }
  const response = { answer: 'Check approvals [S1]', mode: 'local', status: 'answered', external_called: false, uncertainty: [] }
  test('distinguishes unsupported answers from explicit insufficient evidence', () => {
    expect(() => decodeAnswer({ ...response, citations: [] })).toThrow()
    expect(() => decodeAnswer({ ...response, status: 'retrieval_only', citations: [] })).toThrow()
    expect(decodeAnswer({ ...response, answer: 'Unknown', status: 'insufficient_evidence', citations: [] }).citations).toEqual([])
  })
  test('rejects ambiguous references to different chunks', () => {
    expect(() => decodeAnswer({ ...response, citations: [source, { ...source, chunk_id: 'b' }] })).toThrow()
  })
  test.each([{ id: 'S7' }, { version: 1.5 }, { page: 0 }, { excerpt: ' ' }, { chunk_id: '' }])('rejects unusable citation metadata %j', change => {
    expect(() => decodeAnswer({ ...response, citations: [{ ...source, ...change }] })).toThrow()
  })
})
