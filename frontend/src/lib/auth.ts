/** Only the browser holds the HttpOnly refresh credential. No token goes into Query or storage. */
export const roleNames = {
  admin: 'Administrator', analyst: 'Risk Analyst', auditor: 'Internal Auditor', viewer: 'Executive Viewer',
} as const
export type Role = keyof typeof roleNames
export interface Identity {
  id: string
  role: Role
  display_name: string
  department_id: string | null
  department_name: string | null
  is_demo: boolean
  permissions: readonly string[]
}

export type Session =
  | { state: 'checking' | 'signing-out' }
  | { state: 'guest' | 'expired' | 'unavailable' | 'signed-out' | 'unconfirmed' }
  | { state: 'active'; user: Identity }

let session: Session = { state: 'checking' }
let token: { value: string; expires: number; csrf: string } | undefined
let epoch = 0
let refreshing: Promise<void> | undefined
let restoring: Promise<void> | undefined
const listeners = new Set<() => void>()
export function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => { listeners.delete(listener) }
}
export function getSession() { return session }
function publish(value: Session) {
  session = value
  listeners.forEach(listener => listener())
}
function clear(state: 'guest' | 'expired' | 'unavailable' | 'signing-out') {
  epoch++
  token = undefined
  publish({ state })
  window.dispatchEvent(new Event('risklens-auth-changed'))
}
function csrf(): string {
  return document.cookie.split(/;\s*/).find(value => value.startsWith('risklens_csrf='))?.split('=')[1] ?? ''
}

class AuthenticationError extends Error {
  constructor(public readonly status: number) {
    super(status === 429 ? 'Too many attempts. Try again later.' : 'Authentication request failed.')
  }
}

export function decodeIdentity(value: unknown): Identity {
  if (!value || typeof value !== 'object') throw new Error('Invalid account response.')
  const user = value as Partial<Identity>
  if (typeof user.id !== 'string' || !user.id || typeof user.display_name !== 'string' ||
      !user.display_name.trim() || typeof user.role !== 'string' || !Object.hasOwn(roleNames, user.role) ||
      (user.department_id !== null && typeof user.department_id !== 'string') ||
      (user.role !== 'admin' && !user.department_id) ||
      (user.department_name !== null && typeof user.department_name !== 'string') ||
      typeof user.is_demo !== 'boolean' || !Array.isArray(user.permissions) ||
      !user.permissions.every((grant: unknown) => typeof grant === 'string') ||
      !user.permissions.includes('GET /api/v1/auth/me')) throw new Error('Invalid account response.')
  return user as Identity
}

async function exchange(action: 'login' | 'refresh' | 'logout', body: unknown = {}) {
  const version = epoch
  const response = await fetch(`/api/v1/auth/${action}`, {
    method: 'POST', credentials: 'same-origin', signal: AbortSignal.timeout(10_000),
    headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf(), Accept: 'application/json' },
    body: JSON.stringify(body),
  })
  if (!response.ok) throw new AuthenticationError(response.status)
  if (action === 'logout') return
  const data: unknown = await response.json()
  if (typeof data !== 'object' || data === null || !('access_token' in data) ||
      typeof data.access_token !== 'string' || !data.access_token || !('expires_in' in data) ||
      typeof data.expires_in !== 'number' || !Number.isInteger(data.expires_in) ||
      data.expires_in <= 0 || data.expires_in > 900) throw new Error('Invalid authentication response.')
  if (epoch !== version) throw new Error('Account changed.')
  token = { value: data.access_token, expires: Date.now() + data.expires_in * 1000, csrf: csrf() }
}

export async function login(email: string, password: string): Promise<void> {
  await refreshing?.catch(() => undefined)
  clear('guest')
  await exchange('login', { email, password })
}

function failureState(error: unknown) {
  return error instanceof AuthenticationError && [401, 403].includes(error.status) ? 'expired' : 'unavailable'
}

export async function restoreSession(): Promise<void> {
  if (!refreshing) {
    const version = epoch
    refreshing = exchange('refresh').catch((error: unknown) => {
      if (version === epoch) clear(failureState(error))
      throw error
    }).finally(() => { refreshing = undefined })
  }
  return refreshing
}

export async function logout(): Promise<void> {
  const pending = refreshing
  clear('signing-out')
  const version = epoch
  await pending?.catch(() => undefined)
  try {
    await exchange('logout')
    if (epoch === version) publish({ state: 'signed-out' })
  } catch (error) {
    if (epoch === version) publish({ state: 'unconfirmed' })
    throw error
  }
}

/** Refuse to rotate into another tab's session under the old user's cached views. */
export async function ensureFresh() {
  if (refreshing) return refreshing
  if (token && token.csrf !== csrf()) {
    clear('expired')
    throw new Error('Session changed. Sign in again.')
  }
  if (!token || token.expires <= Date.now() + 5000) await restoreSession()
}

export async function apiFetch(path: `/api/v1/${string}`, init: RequestInit = {}, protectedRequest = true): Promise<Response> {
  const version = epoch
  const headers = new Headers(init.headers)
  if (protectedRequest) {
    await ensureFresh()
    if (!token || version !== epoch) throw new Error('Account changed.')
    headers.set('Authorization', `Bearer ${token.value}`)
  }
  const response = await fetch(path, { ...init, headers, credentials: 'same-origin', cache: 'no-store' })
  if (protectedRequest && version !== epoch) throw new Error('Account changed.')
  if (protectedRequest && response.status === 401) {
    clear('expired')
    throw new AuthenticationError(401)
  }
  return response
}

async function identify() {
  const version = epoch
  try {
    const response = await apiFetch('/api/v1/auth/me', { signal: AbortSignal.timeout(10_000) })
    if (!response.ok) throw new AuthenticationError(response.status)
    const user = decodeIdentity(await response.json())
    if (version === epoch) publish({ state: 'active', user })
  } catch (error) {
    if (version === epoch) clear(failureState(error))
    throw error
  }
}

// Coalesce boot, including React Strict Mode's second mount.
export function initializeSession() {
  if (restoring) return restoring
  if (session.state !== 'checking' && session.state !== 'unavailable') return Promise.resolve()
  if (!csrf()) {
    publish({ state: 'guest' })
    return Promise.resolve()
  }
  publish({ state: 'checking' })
  restoring = identify().catch(() => undefined).finally(() => { restoring = undefined })
  return restoring
}

export async function signIn(email: string, password: string) {
  try {
    await login(email.trim(), password)
    await identify()
  } catch (error) {
    if (error instanceof AuthenticationError) {
      if (error.status === 429) throw error
      if (error.status === 401) throw new Error('Check your email and password and try again.', { cause: error })
    }
    throw new Error('Sign-in is unavailable. Check your connection or contact your administrator.', { cause: error })
  }
}
