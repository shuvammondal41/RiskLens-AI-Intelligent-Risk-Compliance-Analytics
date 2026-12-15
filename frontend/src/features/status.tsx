import { useQuery } from '@tanstack/react-query'
import { Activity, RefreshCw } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Status } from '@/components/ui/status'
import { getHealth } from '@/lib/api'

export function StatusPage() {
  const health = useQuery({ queryKey: ['health'], queryFn: ({ signal }) => getHealth(signal), retry: false })
  const state = health.isFetching ? 'Checking connection' : health.isError ? 'Connection unavailable' : 'API connected'
  return <>
    <h1>System status</h1>
    <section aria-labelledby="connection-heading" className="panel max-w-3xl p-panel">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 id="connection-heading" className="flex items-center gap-2"><Activity aria-hidden className="size-5 text-accent" />Backend connection</h2>
          <p role="status" className="mt-3">
            <Status tone={health.isFetching ? 'neutral' : health.isError ? 'warning' : 'success'}>{state}</Status>
          </p>
        </div>
        <Button onClick={() => void health.refetch()} disabled={health.isFetching}><RefreshCw />Check connection</Button>
      </div>
      {health.isError && <p role="alert" className="mt-5 text-sm text-danger">{health.error.message}</p>}
      {health.data && !health.isError && <dl className="mt-6 flex flex-wrap gap-6 border-t pt-5 text-sm sm:gap-16">
        <div><dt className="text-muted-foreground">Service</dt><dd className="mt-1 font-medium">{health.data.service}</dd></div>
        <div><dt className="text-muted-foreground">Last successful check</dt><dd className="mt-1 font-medium">{new Date(health.dataUpdatedAt).toLocaleTimeString()}</dd></div>
      </dl>}
      <p className="mt-5 text-body text-muted-foreground">This check measures API connectivity only. Database readiness and account permissions are checked separately.</p>
      {import.meta.env.DEV && health.isSuccess && <a className="text-link mt-4 inline-flex text-body" href="/docs" target="_blank" rel="noopener noreferrer">Open development API documentation</a>}
    </section>
  </>
}
