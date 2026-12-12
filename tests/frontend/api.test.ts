import { ApiError, getHealth } from '../../frontend/src/lib/api'

test('rejects non-success status without exposing response body', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('private details', { status: 503 })))
  await expect(getHealth()).rejects.toEqual(new ApiError('The API returned HTTP 503.', 503))
})

test('rejects malformed JSON', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('<html>proxy error</html>')))
  await expect(getHealth()).rejects.toThrow('invalid response')
})

test('validates the health response rather than trusting a type assertion', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ status: 'ok', service: 'wrong-service' }))))
  await expect(getHealth()).rejects.toThrow('unexpected health response')
})
