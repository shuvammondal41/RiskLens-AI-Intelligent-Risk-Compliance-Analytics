import { CircleAlert, Inbox, RefreshCw, type LucideIcon } from 'lucide-react'
import { Component, type ReactNode } from 'react'
import { Button } from './button'
import { cn } from '@/lib/utils'

export function EmptyState({ title, children, icon: Icon = Inbox, action, heading: Heading = 'h2' }: {
  title: string; children?: ReactNode; icon?: LucideIcon; action?: ReactNode; heading?: 'h1' | 'h2'
}) {
  return <div className="flex flex-col items-center px-5 py-12 text-center">
    <Icon aria-hidden className="mb-3 size-7 text-muted-foreground" />
    <Heading className={Heading === 'h1' ? 'text-section' : 'text-sm'}>{title}</Heading>
    {children && <p className="mt-1.5 max-w-md text-body text-muted-foreground">{children}</p>}
    {action && <div className="mt-4">{action}</div>}
  </div>
}

export function ErrorState({ message, retry }: { message: string; retry?: () => void }) {
  return <div role="alert" className="flex flex-wrap items-center gap-3 rounded-panel border bg-card p-5 text-body">
    <CircleAlert aria-hidden className="size-5 text-danger" />
    <p className="min-w-36 flex-1">{message}</p>
    {retry && <Button variant="outline" onClick={retry}><RefreshCw />Try again</Button>}
  </div>
}

/** Keep navigation available after a rendering failure or a stale lazy-loaded chunk. */
export class PageBoundary extends Component<{ children: ReactNode }> {
  state = { failed: false }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  render() {
    if (!this.state.failed) return this.props.children
    return <div role="alert" className="panel">
      <EmptyState heading="h1" title="Page unavailable" icon={CircleAlert}
        action={<Button variant="outline" onClick={() => window.location.reload()}><RefreshCw />Reload page</Button>}>
        This page couldn’t be displayed. Reload it or choose another page from the navigation.
      </EmptyState>
    </div>
  }
}

export function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden className={cn('animate-pulse rounded-md bg-muted', className)} />
}
export function LoadingState({ label = 'Loading records' }: { label?: string }) {
  return <div className="panel space-y-4 p-panel" role="status">
    <span className="sr-only">{label}</span>
    <Skeleton className="h-5 w-1/3" />
    <Skeleton className="h-9 w-full" /><Skeleton className="h-9 w-full" /><Skeleton className="h-9 w-3/4" />
  </div>
}
