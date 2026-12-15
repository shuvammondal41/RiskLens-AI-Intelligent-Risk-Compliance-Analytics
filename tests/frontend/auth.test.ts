import { afterEach, beforeEach, expect, test, vi } from 'vitest'

beforeEach(() => { vi.resetModules(); document.cookie = 'risklens_csrf=test-csrf; path=/' })
afterEach(() => { vi.unstubAllGlobals(); document.cookie = 'risklens_csrf=; Max-Age=0; path=/' })

function tokenResponse() { return new Response(JSON.stringify({ access_token: 'unit-test-token', expires_in: 300 })) }

test('login keeps token in memory and sends bearer only to protected calls', async () => {
  const storage = vi.spyOn(Storage.prototype, 'setItem')
  const fetcher = vi.fn().mockResolvedValueOnce(tokenResponse()).mockResolvedValueOnce(new Response('{}'))
  vi.stubGlobal('fetch', fetcher)
  const { login, apiFetch } = await import('../../frontend/src/lib/auth')
  await login('analyst@example.invalid', 'test fixture password')
  await apiFetch('/api/v1/auth/me')
  expect(storage).not.toHaveBeenCalled()
  expect(fetcher.mock.calls[0][1].credentials).toBe('same-origin')
  expect(fetcher.mock.calls[0][1].headers['X-CSRF-Token']).toBe('test-csrf')
  expect(new Headers(fetcher.mock.calls[1][1].headers).get('Authorization')).toBe('Bearer unit-test-token')
})

test('parallel session restore rotates once within the tab', async () => {
  const fetcher = vi.fn().mockImplementation(async () => { await Promise.resolve(); return tokenResponse() })
  vi.stubGlobal('fetch', fetcher)
  const { restoreSession } = await import('../../frontend/src/lib/auth')
  await Promise.all([restoreSession(), restoreSession(), restoreSession()])
  expect(fetcher).toHaveBeenCalledTimes(1)
  expect(fetcher.mock.calls[0][0]).toBe('/api/v1/auth/refresh')
})

test('logout clears memory and protected access needs fresh refresh', async () => {
  const fetcher = vi.fn().mockResolvedValueOnce(tokenResponse()).mockResolvedValueOnce(new Response(null, { status: 204 })).mockResolvedValueOnce(new Response('{}', { status: 401 }))
  vi.stubGlobal('fetch', fetcher)
  const { login, logout, apiFetch } = await import('../../frontend/src/lib/auth')
  await login('analyst@example.invalid', 'test fixture password')
  await logout()
  await expect(apiFetch('/api/v1/users')).rejects.toThrow('Authentication request failed')
  expect(fetcher.mock.calls[2][0]).toBe('/api/v1/auth/refresh')
})

test('failed revocation is surfaced and authentication errors hide server bodies', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('private token details', { status: 500 })))
  const { logout } = await import('../../frontend/src/lib/auth')
  await expect(logout()).rejects.toThrow('Authentication request failed.')
})

test('public health request sends no authorization credential', async () => {
  const fetcher = vi.fn().mockResolvedValue(new Response('{}'))
  vi.stubGlobal('fetch', fetcher)
  const { apiFetch } = await import('../../frontend/src/lib/auth')
  await apiFetch('/api/v1/health', {}, false)
  expect(new Headers(fetcher.mock.calls[0][1].headers).has('Authorization')).toBe(false)
})

const identity = {
  id: 'a', role: 'analyst', display_name: 'Test analyst', department_id: 'dept',
  department_name: 'Finance', is_demo: true, permissions: ['GET /api/v1/auth/me'],
}

test('boot coalesces refresh, checks the account and rejects a changed browser session', async () => {
  const fetcher = vi.fn().mockResolvedValueOnce(tokenResponse()).mockResolvedValueOnce(Response.json(identity))
  vi.stubGlobal('fetch', fetcher)
  const auth = await import('../../frontend/src/lib/auth')
  await Promise.all([auth.initializeSession(), auth.initializeSession()])
  expect(fetcher.mock.calls.map(call => call[0])).toEqual(['/api/v1/auth/refresh', '/api/v1/auth/me'])
  expect(auth.getSession()).toEqual({ state: 'active', user: identity })
  document.cookie = 'risklens_csrf=other-tab; path=/'
  await expect(auth.apiFetch('/api/v1/risks')).rejects.toThrow('Session changed')
  expect(auth.getSession().state).toBe('expired')
  expect(fetcher).toHaveBeenCalledTimes(2)
})

test('a revoked bearer expires the local identity without retrying a write', async () => {
  const fetcher = vi.fn().mockResolvedValueOnce(tokenResponse()).mockResolvedValueOnce(Response.json(identity))
    .mockResolvedValueOnce(new Response(null, { status: 401 }))
  vi.stubGlobal('fetch', fetcher)
  const auth = await import('../../frontend/src/lib/auth')
  await auth.initializeSession()
  await expect(auth.apiFetch('/api/v1/risks', { method: 'POST' })).rejects.toThrow()
  expect(auth.getSession()).toEqual({ state: 'expired' })
  expect(fetcher).toHaveBeenCalledTimes(3)
})

test('short-lived token is renewed before the next protected call', async () => {
  const fetcher = vi.fn().mockResolvedValueOnce(tokenResponse()).mockResolvedValueOnce(Response.json(identity))
    .mockResolvedValueOnce(Response.json({ access_token: 'replacement', expires_in: 300 }))
    .mockResolvedValueOnce(Response.json([]))
  vi.stubGlobal('fetch', fetcher)
  const auth = await import('../../frontend/src/lib/auth')
  await auth.initializeSession()
  vi.spyOn(Date, 'now').mockReturnValue(Date.now() + 299_000)
  await auth.apiFetch('/api/v1/risks')
  expect(fetcher.mock.calls[2][0]).toBe('/api/v1/auth/refresh')
  expect(new Headers(fetcher.mock.calls[3][1].headers).get('Authorization')).toBe('Bearer replacement')
})

test('malformed identity and expired cookies never activate a workspace', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValueOnce(tokenResponse()).mockResolvedValueOnce(Response.json({ role: 'admin' }))
    .mockResolvedValueOnce(new Response(null, { status: 401 })))
  const auth = await import('../../frontend/src/lib/auth')
  await auth.initializeSession()
  expect(auth.getSession().state).toBe('unavailable')
  await auth.initializeSession()
  expect(auth.getSession().state).toBe('expired')
})

test('late responses from a previous sign-in cannot expire a new account', async () => {
  let resolve!: (response: Response) => void
  const pending = new Promise<Response>(done => { resolve = done })
  const fetcher = vi.fn().mockResolvedValueOnce(tokenResponse()).mockResolvedValueOnce(Response.json(identity))
    .mockReturnValueOnce(pending).mockResolvedValueOnce(tokenResponse())
    .mockResolvedValueOnce(Response.json({ ...identity, id: 'b' }))
  vi.stubGlobal('fetch', fetcher)
  const auth = await import('../../frontend/src/lib/auth')
  await auth.initializeSession()
  const response = auth.apiFetch('/api/v1/risks')
  await vi.waitFor(() => expect(fetcher).toHaveBeenCalledTimes(3))
  await auth.signIn('b@example.invalid', 'test only')
  resolve(new Response(null, { status: 401 }))
  await expect(response).rejects.toThrow('Account changed.')
  expect(auth.getSession()).toMatchObject({ state: 'active', user: { id: 'b' } })
})
