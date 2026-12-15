import { Check } from 'lucide-react'
import { Select } from '@/components/ui/fields'
import { roleNames } from '@/lib/auth'
import { navigationFor } from '@/lib/navigation'
import { updatePreferences, usePreferences } from '@/lib/preferences'
import { notify } from '@/lib/toast'
import { useWorkspace } from '@/lib/workspace'

export default function Settings() {
  const { user } = useWorkspace()
  const preferences = usePreferences()
  return <>
    <h1>Settings</h1>
    <section className="panel max-w-3xl p-panel">
      <h2>Workspace preferences</h2>
      <p className="mt-1 text-body text-muted-foreground">Changes apply to this browser.</p>
      <div className="mt-5 grid gap-5 sm:grid-cols-2">
        <label className="flex flex-col gap-2 text-body font-medium">Theme
          <Select value={preferences.theme} onChange={event => {
            updatePreferences({ theme: event.target.value === 'dark' ? 'dark' : 'light' })
            notify('Theme updated')
          }}><option value="light">Light</option><option value="dark">Dark</option></Select>
        </label>
        <label className="flex flex-col gap-2 text-body font-medium">Desktop sidebar
          <Select value={preferences.collapsed ? 'collapsed' : 'expanded'} onChange={event => {
            updatePreferences({ collapsed: event.target.value === 'collapsed' })
            notify('Sidebar preference updated')
          }}><option value="expanded">Expanded</option><option value="collapsed">Icons only</option></Select>
        </label>
      </div>
    </section>
    <section className="panel max-w-3xl p-panel">
      <h2>Account access</h2>
      <p className="mt-1 text-body text-muted-foreground">{roleNames[user.role]} · {user.department_name ?? (user.department_id ? 'Assigned department' : 'Organization-wide')}</p>
      <p className="mt-2 text-body text-muted-foreground">These pages reflect your current backend grants. Role policy editing is unavailable here; administrators can change a user’s assigned role on the Users page.</p>
      <ul className="mt-5 grid gap-3 text-body sm:grid-cols-2">{navigationFor(user).map(item =>
        <li key={item.path} className="flex items-center gap-2"><Check aria-hidden className="size-4 text-success" />{item.title}</li>)}</ul>
    </section>
  </>
}
