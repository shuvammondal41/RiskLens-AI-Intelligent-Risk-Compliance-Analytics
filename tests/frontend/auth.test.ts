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
