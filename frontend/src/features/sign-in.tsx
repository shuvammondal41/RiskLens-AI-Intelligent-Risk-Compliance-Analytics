import { useState, type FormEvent } from 'react'
import { login, logout, restoreSession } from '@/lib/auth'
import { getJson } from '@/lib/api'

export function SignInPage() {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [message, setMessage] = useState('Use an account created by an administrator or the explicit local seed command.')
  const [busy, setBusy] = useState(false)
  async function action(run: () => Promise<void>, success: string) {
    setBusy(true)
    try { await run(); setMessage(success) }
    catch (error) { setMessage(error instanceof Error ? error.message : 'Authentication failed.') }
    finally { setPassword(''); setBusy(false) }
  }
  async function submit(event: FormEvent) {
    event.preventDefault()
    await action(async () => { await login(email, password); await getJson('/api/v1/auth/me') }, 'Signed in. Server permissions apply to every protected request.')
  }
  return <section className="max-w-xl space-y-6">
    <h1 className="text-3xl font-semibold">Account access</h1>
    <p className="text-muted-foreground">Synthetic portfolio workspace. Access requires an active assigned account.</p>
    <form onSubmit={event => { void submit(event) }} className="space-y-4">
      <label className="block">Email<input className="mt-2 block w-full rounded border p-3" type="email" autoComplete="username" required maxLength={320} value={email} onChange={event => { setEmail(event.target.value) }} /></label>
      <label className="block">Password<input className="mt-2 block w-full rounded border p-3" type="password" autoComplete="current-password" required maxLength={128} value={password} onChange={event => { setPassword(event.target.value) }} /></label>
      <button disabled={busy} className="rounded bg-primary px-5 py-3 text-primary-foreground disabled:opacity-50">Sign in</button>
    </form>
    <div className="flex gap-4">
      <button disabled={busy} className="underline" onClick={() => { void action(restoreSession, 'Session restored.') }}>Restore session</button>
      <button disabled={busy} className="underline" onClick={() => { void action(logout, 'Signed out; server session revoked.') }}>Sign out</button>
    </div>
    <p role="status" className="text-sm">{message}</p>
  </section>
}
