import { apiFetch } from './auth'

export class ApiError extends Error {
  constructor(message: string, public readonly status?: number) {
    super(message)
    this.name = 'ApiError'
  }
}

export async function getJson(path: `/api/v1/${string}`, signal?: AbortSignal): Promise<unknown> {
  const timeout = AbortSignal.timeout(5000)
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
    throw new ApiError(`The API returned HTTP ${response.status}.`, response.status)
  }
  try {
    return await response.json() as unknown
  } catch {
    throw new ApiError('The API returned an invalid response.')
  }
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
