import { lazy, useEffect } from 'react'
import { BrowserRouter, Link, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { LockKeyhole } from 'lucide-react'
import { Layout } from '@/components/layout'
import { Brand } from '@/components/shell/brand'
import { ThemeToggle } from '@/components/shell/theme-toggle'
import { Button } from '@/components/ui/button'
import { EmptyState } from '@/components/ui/states'
import { Toaster } from '@/components/ui/toaster'
import { SignInPage } from '@/features/sign-in'
import { StatusPage } from '@/features/status'
import { destinations, pageInfo, permitted, returnPath, type Destination } from '@/lib/navigation'
import { useSession, useSessionLifecycle } from '@/lib/use-session'
import { useWorkspace } from '@/lib/workspace'

const ExecutiveDashboard = lazy(() => import('@/features/dashboard/executive'))
const Dashboard = lazy(() => import('@/features/dashboard/dashboard'))
const Catalog = lazy(() => import('@/features/catalog'))
const Copilot = lazy(() => import('@/features/copilot').then(m => ({ default: m.CopilotPage })))
const Settings = lazy(() => import('@/features/settings'))
const Transactions = lazy(() => import('@/features/transactions'))
const Controls = lazy(() => import('@/features/controls'))
const DataQuality = lazy(() => import('@/features/data-quality'))

function ProtectedLayout() {
  const session = useSession()
  const { pathname } = useLocation()
  if (session.state === 'active') return <Layout key={session.user.id} user={session.user} />
  if (/^\/status\/*$/i.test(pathname)) return <div className="mx-auto max-w-3xl px-page">
    <header className="flex min-h-20 flex-wrap items-center justify-between gap-2">
      <Brand inverse={false} />
      <div className="flex items-center gap-2"><ThemeToggle /><Button asChild><Link to="/sign-in">Sign in</Link></Button></div>
    </header>
    <main id="main" className="space-y-gutter py-page"><StatusPage /></main>
  </div>
  return <Navigate replace to="/sign-in" state={{ from: pathname }} />
}

function DestinationPage({ item }: { item: Destination }) {
  const { user } = useWorkspace()
  if (!permitted(user, item)) return <section className="panel">
    <EmptyState heading="h1" title="Access restricted" icon={LockKeyhole}
      action={<Button asChild><Link to={returnPath(null, user)}>Return to workspace</Link></Button>}>
      Your current account does not have access to this page. Contact your administrator if you need a different role.
    </EmptyState>
  </section>
  switch (item.path) {
    case '/': return <ExecutiveDashboard />
    case '/heatmap': case '/reports': return <Dashboard page={item.path} />
    case '/copilot': return <Copilot />
    case '/transactions': return <Transactions />
    case '/controls': return <Controls />
    case '/data-quality': return <DataQuality />
    case '/settings': return <Settings />
    default: return <Catalog page={item.path} />
  }
}

export function AppRoutes() {
  useSessionLifecycle()
  const session = useSession()
  const { pathname } = useLocation()
  const { title } = pageInfo(pathname, session.state === 'active' ? session.user : undefined)
  useEffect(() => { document.title = title + ' | RiskLens AI' }, [title])
  if (session.state === 'checking' || session.state === 'signing-out') return <main className="grid min-h-dvh place-content-center justify-items-center gap-5">
    <Brand inverse={false} />
    <p role="status" className="text-body text-muted-foreground">{session.state === 'checking' ? 'Checking session…' : 'Signing out…'}</p>
  </main>
  return <>
    <Routes>
      <Route path="/sign-in" element={<SignInPage />} />
      <Route element={<ProtectedLayout />}>
        {destinations.map(item => <Route key={item.path} path={item.path} element={<DestinationPage key={item.path} item={item} />} />)}
        <Route path="/status" element={<StatusPage />} />
        <Route path="*" element={<div className="panel"><EmptyState heading="h1" title="Page not found"
          action={<Button asChild><Link to="/">Return to dashboard</Link></Button>}>Check the address or choose a page from the navigation.</EmptyState></div>} />
      </Route>
    </Routes>
    <Toaster />
  </>
}

export function App() { return <BrowserRouter><AppRoutes /></BrowserRouter> }
