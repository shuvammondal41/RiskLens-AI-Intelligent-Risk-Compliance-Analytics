import { useQuery } from '@tanstack/react-query'
import { Button } from '@/components/ui/button'
import { getHealth } from '@/lib/api'

export function StatusPage() {
  const health = useQuery({ queryKey: ['health'], queryFn: ({ signal }) => getHealth(signal), retry: false })
  const state = health.isFetching ? 'Checking connection' : health.isError ? 'Connection unavailable' : 'API connected'
  return <>
    <h1 className="text-3xl font-semibold tracking-tight md:text-4xl">System status</h1>
    <p className="mt-4 max-w-2xl text-muted-foreground leading-7">Check the connection to your RiskLens workspace before beginning an investigation.</p>
    <section aria-labelledby="connection-heading" className="mt-10 rounded-xl border border-border bg-white p-6 md:p-8">
      <div className="flex flex-col gap-5 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 id="connection-heading" className="text-lg font-semibold">Backend connection</h2>
          <p role="status" aria-live="polite" className="mt-3 flex items-center gap-2 text-sm">
            <span aria-hidden="true" className={`size-2.5 rounded-full ${health.isFetching ? 'bg-slate-400' : health.isError ? 'bg-amber-600' : 'bg-teal-700'}`} />
            {state}
          </p>
        </div>
        <Button onClick={() => void health.refetch()} disabled={health.isFetching}>Check connection</Button>
      </div>
      {health.isError && <p role="alert" className="mt-5 text-sm text-amber-900">{health.error.message}</p>}
      {health.data && !health.isError && <dl className="mt-6 border-t border-border pt-5 text-sm sm:flex sm:gap-16">
        <div><dt className="text-muted-foreground">Service</dt><dd className="mt-1 font-medium">{health.data.service}</dd></div>
        <div className="mt-4 sm:mt-0"><dt className="text-muted-foreground">Last successful check</dt><dd className="mt-1 font-medium">{new Date(health.dataUpdatedAt).toLocaleTimeString()}</dd></div>
      </dl>}
    </section>
    <div className="mt-8 border-l-2 border-teal-700 pl-5">
      <h2 className="font-semibold">Development foundation</h2>
      <p className="mt-2 max-w-2xl text-sm leading-6 text-muted-foreground">This check confirms API liveness. It does not confirm database readiness. Transaction analysis, automated controls, and AI recommendations are planned for later phases.</p>
    </div>
  </>
}
