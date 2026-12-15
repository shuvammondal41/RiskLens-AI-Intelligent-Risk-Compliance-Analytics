import { useState, type FormEvent } from 'react'
import { Activity, ArrowRight, Eye, EyeOff, LockKeyhole, Mail, ShieldAlert } from 'lucide-react'
import { Link, Navigate, useLocation } from 'react-router-dom'
import { Brand } from '@/components/shell/brand'
import { SignInArt } from '@/components/shell/sign-in-art'
import { ThemeToggle } from '@/components/shell/theme-toggle'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/fields'
import { Dialog } from '@/components/ui/overlay'
import { initializeSession, logout, signIn } from '@/lib/auth'
import { returnPath } from '@/lib/navigation'
import { useSession } from '@/lib/use-session'

export function SignInPage() {
  const session = useSession()
  const location = useLocation()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [visible, setVisible] = useState(false)
  const [help, setHelp] = useState(false)
  if (session.state === 'active') return <Navigate replace to={returnPath(location.state, session.user)} />
  const expired = session.state === 'expired'
  const failedLogout = session.state === 'unconfirmed'
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    const form = event.currentTarget
    const data = new FormData(form)
    setBusy(true)
    setError('')
    try { await signIn(String(data.get('email')), String(data.get('password'))) }
    catch (error) {
      setError(error instanceof Error ? error.message : 'Sign-in failed. Try again.')
      const password = form.elements.namedItem('password')
      if (password instanceof HTMLInputElement) { password.value = ''; password.focus() }
    } finally { setBusy(false); setVisible(false) }
  }
  return <main className="grid min-h-dvh bg-card lg:grid-cols-[46%_1fr]">
    <section aria-label="RiskLens AI" className="hidden min-h-[34rem] flex-col justify-between bg-sidebar px-[4.4vw] py-[6vh] text-white lg:flex">
      <Brand />
      <div className="mx-auto w-full max-w-[29rem] py-8">
        <SignInArt />
        <p className="mt-8 text-[1.625rem] font-semibold tracking-tight">Enterprise risk intelligence</p>
        <p className="mt-2 max-w-md text-[15px] leading-6 text-sidebar-foreground">Investigate transactions, review internal controls and track remediation across procure-to-pay.</p>
      </div>
      <p className="text-caption text-sidebar-muted">Independent portfolio project · Synthetic data</p>
    </section>
    <div className="relative flex min-w-0 flex-col px-6 sm:px-10">
      <div className="flex min-h-20 items-center justify-between lg:justify-end">
        <div className="lg:hidden"><Brand inverse={false} /></div><ThemeToggle />
      </div>
      <div className="mx-auto my-auto w-full max-w-[24rem] py-7">
        <h1 className="text-[1.75rem]">{expired ? 'Session expired' : 'Sign in'}</h1>
        <p className="mt-2 leading-6 text-muted-foreground">{expired ? 'Sign in again to continue to your workspace.' : 'Use your assigned RiskLens AI account.'}</p>
        {session.state === 'signed-out' && <p role="status" className="mt-5 rounded-md bg-success-soft p-3 text-success">You’ve signed out.</p>}
        {failedLogout && <div role="alert" className="mt-5 space-y-2 rounded-md bg-danger-soft p-3 text-body text-danger">
          <p>This tab has signed out. Server sign-out could not be confirmed.</p>
          <button type="button" className="font-semibold underline" onClick={() => { void logout().catch(() => undefined) }}>Retry server sign-out</button>
        </div>}
        {session.state === 'unavailable' && !error && <div role="alert" className="mt-5 rounded-md bg-warning-soft p-3 text-body text-warning">
          We couldn’t verify the previous session. <button type="button" onClick={() => { void initializeSession() }} className="font-semibold underline">Retry</button>
        </div>}
        <form onSubmit={event => { void submit(event) }} className="mt-7 space-y-5">
          <div><label className="font-medium" htmlFor="email">Work email</label>
            <div className="relative mt-2">
              <Mail className="absolute top-3 left-3 size-[18px] text-muted-foreground" aria-hidden />
              <Input id="email" type="email" name="email" autoComplete="username" placeholder="you@company.com" required maxLength={320} className="h-11 pl-10 sm:h-11 sm:text-sm" />
            </div>
          </div>
          <div><label className="font-medium" htmlFor="password">Password</label>
            <div className="relative mt-2">
              <LockKeyhole className="absolute top-3 left-3 size-[18px] text-muted-foreground" aria-hidden />
              <Input id="password" name="password" type={visible ? 'text' : 'password'} autoComplete="current-password" required maxLength={128} className="h-11 pr-12 pl-10 sm:h-11 sm:text-sm" />
              <Button variant="ghost" size="icon" className="absolute inset-y-0 right-0 sm:size-11" onClick={() => setVisible(!visible)}
                aria-label={visible ? 'Hide password' : 'Show password'}>{visible ? <EyeOff /> : <Eye />}</Button>
            </div>
          </div>
          {error && <div role="alert" className="flex gap-2 text-body text-danger"><ShieldAlert className="size-5 shrink-0" aria-hidden />{error}</div>}
          <Button type="submit" size="lg" className="w-full" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}<ArrowRight /></Button>
        </form>
        <div className="mt-5 text-center text-body">
          <button type="button" className="text-link py-1.5" onClick={() => setHelp(true)}>Need help signing in?</button>
        </div>
      </div>
      <div className="flex min-h-20 items-center justify-center gap-2 text-caption text-muted-foreground">
        <span className="lg:hidden">Synthetic data ·</span>
        <Link to="/status" className="inline-flex min-h-10 items-center gap-1.5 hover:text-accent hover:underline"><Activity aria-hidden size={15} />System status</Link>
      </div>
    </div>
    <Dialog open={help} onOpenChange={setHelp} title="Account access">
      <p className="leading-6">Ask your RiskLens administrator to create or reactivate your account, assign your department, or reset your password.</p>
      <p className="mt-3 leading-6 text-muted-foreground">If the service is unavailable, check the API connection before trying again.</p>
      <Button asChild variant="outline" className="mt-5"><Link to="/status">Check system status</Link></Button>
    </Dialog>
  </main>
}
