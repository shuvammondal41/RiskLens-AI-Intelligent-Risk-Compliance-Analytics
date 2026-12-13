/** Access token exists only in memory; the refresh credential is HttpOnly. */
let accessToken: string | undefined
let expiresAt = 0
let epoch = 0
let refreshing: Promise<void> | undefined
function changed() { window.dispatchEvent(new Event('risklens-auth-changed')) }
function clear() { accessToken = undefined; expiresAt = 0; epoch += 1; changed() }
function csrf(): string {
  return document.cookie.split('; ').find(value => value.startsWith('risklens_csrf='))?.split('=')[1] ?? ''
}
async function exchange(action: 'login' | 'refresh' | 'logout', body: unknown = {}) {
  const response = await fetch(`/api/v1/auth/${action}`, {
    method: 'POST', credentials: 'same-origin', signal: AbortSignal.timeout(10_000),
    headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf(), Accept: 'application/json' },
    body: JSON.stringify(body),
  })
  if (!response.ok) throw new Error(response.status === 429 ? 'Too many attempts. Try again later.' : 'Authentication request failed.')
  if (action === 'logout') return
  const data: unknown = await response.json()
  if (typeof data !== 'object' || data === null || !('access_token' in data) ||
      typeof data.access_token !== 'string' || !('expires_in' in data) ||
      typeof data.expires_in !== 'number' || data.expires_in <= 0 || data.expires_in > 900) {
    throw new Error('Invalid authentication response.')
  }
  return { token: data.access_token, seconds: data.expires_in }
}
export async function login(email: string, password: string): Promise<void> {
  await refreshing?.catch(() => undefined)
  clear()
  const version = epoch
  const result = await exchange('login', { email, password })
  if (result && version === epoch) { accessToken = result.token; expiresAt = Date.now() + result.seconds * 1000; changed() }
}
export async function restoreSession(): Promise<void> {
  if (!refreshing) {
    const version = epoch
    refreshing = (async () => {
      try {
        const result = await exchange('refresh')
        if (result && version === epoch) { accessToken = result.token; expiresAt = Date.now() + result.seconds * 1000 }
      } catch (error) { if (version === epoch) clear(); throw error }
      finally { refreshing = undefined }
    })()
  }
  return refreshing
}
export async function logout(): Promise<void> {
  await refreshing?.catch(() => undefined)
  clear()
  await exchange('logout') // Local clearing alone does not prove server revocation.
}
export async function apiFetch(path: `/api/v1/${string}`, init: RequestInit = {}, protectedRequest = true): Promise<Response> {
  if (protectedRequest && (!accessToken || expiresAt <= Date.now() + 5000)) await restoreSession()
  const headers = new Headers(init.headers)
  if (protectedRequest && accessToken) headers.set('Authorization', `Bearer ${accessToken}`)
  const response = await fetch(path, { ...init, headers, credentials: 'same-origin' })
  if (protectedRequest && response.status === 401) {
    clear()
    throw new Error('Session expired. Sign in again.')
  }
  return response
}
