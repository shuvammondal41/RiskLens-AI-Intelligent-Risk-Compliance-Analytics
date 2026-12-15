import { Suspense, useEffect, useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import { Drawer } from '@/components/ui/overlay'
import { LoadingState, PageBoundary } from '@/components/ui/states'
import type { Identity } from '@/lib/auth'
import { navigationFor, pageInfo } from '@/lib/navigation'
import { usePreferences } from '@/lib/preferences'
import { cn } from '@/lib/utils'
import type { Workspace } from '@/lib/workspace'
import { Header } from './shell/header'
import { Sidebar } from './shell/sidebar'
import { WorkspaceSearch } from './shell/search'

export function Layout({ user }: { user: Identity }) {
  const { pathname } = useLocation()
  const { collapsed } = usePreferences()
  const [datasetId, setDatasetId] = useState<string>()
  const [overlay, setOverlay] = useState<'search' | 'navigation' | null>(null)
  const items = navigationFor(user)
  const current = pageInfo(pathname, user)
  useEffect(() => {
    const shortcut = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        if (!document.querySelector('[role="dialog"]')) setOverlay('search')
      }
    }
    const desktop = window.matchMedia('(min-width: 1024px)')
    const resize = () => { if (desktop.matches) setOverlay(open => open === 'navigation' ? null : open) }
    desktop.addEventListener('change', resize)
    window.addEventListener('keydown', shortcut)
    return () => {
      desktop.removeEventListener('change', resize)
      window.removeEventListener('keydown', shortcut)
    }
  }, [])
  useEffect(() => {
    const frame = requestAnimationFrame(() => {
      const main = document.getElementById('main')
      main?.focus({ preventScroll: true })
      window.scrollTo(0, 0)
    })
    return () => cancelAnimationFrame(frame)
  }, [pathname])
  return <div className={cn('min-h-dvh lg:grid', collapsed ? 'lg:grid-cols-[72px_minmax(0,1fr)]' : 'lg:grid-cols-[238px_minmax(0,1fr)]')}>
    <a href="#main" className="skip-link">Skip to content</a>
    <aside className="sticky top-0 hidden h-dvh lg:block"><Sidebar items={items} compact={collapsed} /></aside>
    <Drawer title="Main navigation" open={overlay === 'navigation'} onOpenChange={open => { if (!open) setOverlay(null) }} navigation>
      <Sidebar items={items} close={() => setOverlay(null)} />
    </Drawer>
    {overlay === 'search' && <WorkspaceSearch items={items} close={() => setOverlay(null)} />}
    <div className="min-w-0">
      <Header user={user} current={current}
        openNav={() => setOverlay('navigation')} openSearch={() => setOverlay('search')} />
      <main id="main" tabIndex={-1} className="mx-auto max-w-[1700px] scroll-mt-16 space-y-gutter p-page focus:outline-none">
        <PageBoundary key={pathname}>
          <Suspense fallback={<LoadingState label="Loading page" />}>
            <Outlet context={{ user, datasetId, setDatasetId } satisfies Workspace} />
          </Suspense>
        </PageBoundary>
      </main>
    </div>
  </div>
}
