import { expect, test } from 'vitest'
import { decodeIdentity, type Identity } from '../../frontend/src/lib/auth'
import { destinations, navigationFor, returnPath } from '../../frontend/src/lib/navigation'

const viewer: Identity = {
  id: 'viewer', role: 'viewer', department_id: 'finance', department_name: 'Finance',
  display_name: 'Test account', is_demo: true,
  permissions: ['GET /api/v1/auth/me', 'GET /api/v1/reports/datasets', 'GET /api/v1/reports/executive', 'GET /api/v1/risks/trends', 'GET /api/v1/risks/heatmap'],
}

test('viewer sees only aggregate routes and preferences', () => {
  expect(navigationFor(viewer).map(item => item.path)).toEqual(['/', '/heatmap', '/reports', '/settings'])
})
test('role label alone does not grant access', () => {
  expect(navigationFor({ ...viewer, role: 'admin' })).toEqual(navigationFor(viewer))
  expect(navigationFor({ ...viewer, permissions: ['GET /api/v1/auth/me'] }).map(item => item.path)).toEqual(['/settings'])
})
test('Copilot requires both document access and question permission', () => {
  const user = { ...viewer, role: 'analyst' as const, permissions: [...viewer.permissions, 'GET /api/v1/copilot/documents'] }
  expect(navigationFor(user).map(item => item.path)).toContain('/documents')
  expect(navigationFor(user).map(item => item.path)).not.toContain('/copilot')
})
test('only authorized in-app return paths survive sign-in', () => {
  expect(returnPath({ from: '/reports' }, viewer)).toBe('/reports')
  for (const from of ['//example.invalid', '/users', '/copilot', '/sign-in', '/reports?token=bad']) {
    expect(returnPath({ from }, viewer)).toBe('/')
  }
})
test('every destination has a unique path and nonempty permission requirement', () => {
  expect(new Set(destinations.map(item => item.path)).size).toBe(16)
  expect(destinations.every(item => item.grants.length > 0)).toBe(true)
})
test.each([{ role: 'owner' }, { role: 'constructor' }, { department_id: null }, { permissions: [] },
  { permissions: null }, { display_name: '' }, { permissions: [1] }])('rejects incomplete identity %o', change => {
    expect(() => decodeIdentity({ ...viewer, ...change })).toThrow('Invalid account response.')
  })
