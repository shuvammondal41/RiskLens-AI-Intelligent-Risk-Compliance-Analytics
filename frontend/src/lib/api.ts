import { apiFetch } from './auth'

export class ApiError extends Error {
  constructor(message: string, public readonly status?: number) {
    super(message)
    this.name = 'ApiError'
  }
}

export async function getJson(path: `/api/v1/${string}`, signal?: AbortSignal): Promise<unknown> {
  const timeout = AbortSignal.timeout(15_000)
  let response: Response
  try {
    response = await apiFetch(path, {
      headers: { Accept: 'application/json' },
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
    }, path !== "/api/v1/health" && path !== "/api/v1/ready")
  } catch {
    throw new ApiError('The API could not be reached. Check that the backend is running.')
  }
  if (!response.ok) {
    if (response.status === 403) throw new ApiError('Your account does not have access to these records.', 403)
    if (response.status === 422) throw new ApiError('This request is outside the supported reporting limits. Check your dataset and dates.', 422)
    throw new ApiError(`The API returned HTTP ${response.status}.`, response.status)
  }
  try {
    return await response.json() as unknown
  } catch {
    throw new ApiError('The API returned an invalid response.')
  }
}

export async function sendJson(path: `/api/v1/${string}`, method: 'POST' | 'PUT', body: unknown): Promise<unknown> {
  const response = await apiFetch(path, {
    method, headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
    body: JSON.stringify(body), signal: AbortSignal.timeout(20_000),
  })
  if (!response.ok) {
    let detail = `The API returned HTTP ${response.status}.`
    try {
      const data = await response.json() as { detail?: string }
      if (typeof data.detail === 'string') detail = data.detail
    } catch { /* Preserve the HTTP error. */ }
    throw new ApiError(detail, response.status)
  }
  return response.json() as Promise<unknown>
}

export interface Health { status: 'ok'; service: 'risklens-api' }

export async function getHealth(signal?: AbortSignal): Promise<Health> {
  const body = await getJson('/api/v1/health', signal)
  if (typeof body !== 'object' || body === null || !('status' in body) ||
      !('service' in body) || body.status !== 'ok' || body.service !== 'risklens-api') {
    throw new ApiError('The API returned an unexpected health response.')
  }
  return { status: body.status, service: body.service }
}
