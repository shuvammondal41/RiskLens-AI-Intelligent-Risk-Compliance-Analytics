import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { z } from 'zod'
import { Button } from '@/components/ui/button'
import { Input, Select } from '@/components/ui/fields'
import { Dialog } from '@/components/ui/overlay'
import { sendJson } from '@/lib/api'
import type { RecordRow } from '@/lib/catalog-data'

const role = z.enum(['admin', 'analyst', 'auditor', 'viewer'])
const base = z.object({ role, department_id: z.uuid().nullable() }).refine(item => item.role === 'admin' || item.department_id !== null,
  'A department is required for this role.')
const createSchema = z.object({ email: z.email().max(320), display_name: z.string().trim().min(1).max(160),
  password: z.string().min(15).max(128), role, department_id: z.uuid().nullable() })
  .refine(item => item.role === 'admin' || item.department_id !== null, 'A department is required for this role.')

export function UserForm({ row, close }: { row?: RecordRow; close: () => void }) {
  const cache = useQueryClient()
  const [email, setEmail] = useState('')
  const [name, setName] = useState('')
  const [password, setPassword] = useState('')
  const [roleValue, setRole] = useState(String(row?.role ?? (row ? '' : 'analyst')))
  const [department, setDepartment] = useState(String(row?.department_id ?? ''))
  const [active, setActive] = useState(row?.is_active !== false)
  const save = useMutation({ mutationFn: () => {
    const department_id = department.trim() || null
    if (row) {
      const checked = base.parse({ role: roleValue, department_id })
      const body = { ...checked, is_active: active, ...(password ? { password: z.string().min(15).max(128).parse(password) } : {}) }
      return sendJson(`/api/v1/users/${String(row.id)}`, 'PUT', body)
    }
    return sendJson('/api/v1/users', 'POST', createSchema.parse({ email, display_name: name, password, role: roleValue, department_id }))
  }, onSuccess: () => { void cache.invalidateQueries({ queryKey: ['records'] }); close() } })
  return <Dialog open onOpenChange={open => { if (!open) close() }} title={row ? 'Edit user' : 'Create user'} description="Role and department changes are audited by the backend">
    <form className="space-y-3 text-body" onSubmit={event => { event.preventDefault(); save.mutate() }}>
      {!row && <><label className="block">Email<Input type="email" value={email} onChange={event => setEmail(event.target.value)} /></label>
        <label className="block">Display name<Input value={name} onChange={event => setName(event.target.value)} /></label></>}
      <label className="block">Role<Select value={roleValue} onChange={event => setRole(event.target.value)}>
        <option value="">Select role</option>
        <option value="admin">Administrator</option><option value="analyst">Risk Analyst</option><option value="auditor">Internal Auditor</option>
        <option value="viewer">Executive Viewer</option></Select></label>
      <label className="block">Department ID<Input value={department} onChange={event => setDepartment(event.target.value)} /></label>
      <label className="block">{row ? 'New password (optional)' : 'Password'}<Input type="password" value={password} onChange={event => setPassword(event.target.value)} /></label>
      {row && <label className="flex items-center gap-2"><input type="checkbox" checked={active} onChange={event => setActive(event.target.checked)} />Active</label>}
      <Button type="submit" disabled={save.isPending}>{row ? 'Save user' : 'Create user'}</Button>
      {save.isError && <p role="alert" className="text-danger">{save.error.message}</p>}
    </form>
  </Dialog>
}
