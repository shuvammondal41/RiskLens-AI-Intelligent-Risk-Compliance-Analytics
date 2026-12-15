import { Database, RefreshCw } from 'lucide-react'
import { useInfiniteQuery } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { Button } from '@/components/ui/button'
import { Select } from '@/components/ui/fields'
import { EmptyState, ErrorState, LoadingState } from '@/components/ui/states'
import { getJson } from '@/lib/api'
import { decodeDatasets, type Dataset } from '@/lib/data'
import { useWorkspace } from '@/lib/workspace'

export function PageHeader({ title, children, actions }: { title: string; children?: ReactNode; actions?: ReactNode }) {
  return <div className="flex flex-wrap items-center justify-between gap-3">
    <div className="min-w-0 md:flex-1"><h1>{title}</h1>
      {children && <div className="mt-1.5 text-body text-muted-foreground">{children}</div>}
    </div>
    {actions && <div className="flex min-w-0 flex-wrap items-center gap-2.5">{actions}</div>}
  </div>
}

export function DatasetScope({ title, children }: {
  title: string
  children: (dataset: Dataset, picker: ReactNode) => ReactNode
}) {
  const { user, datasetId, setDatasetId } = useWorkspace()
  const query = useInfiniteQuery({
    queryKey: ['datasets', user.id],
    initialPageParam: 0,
    queryFn: async ({ signal, pageParam }) => decodeDatasets(
      await getJson(`/api/v1/reports/datasets?limit=100&offset=${pageParam}`, signal)),
    getNextPageParam: (last, pages) => last.length === 100 ? pages.length * 100 : undefined,
  })
  if (query.isPending) return <><h1>{title}</h1><LoadingState label="Loading datasets" /></>
  if (query.isError) return <><h1>{title}</h1><ErrorState message={query.error.message} retry={() => void query.refetch()} /></>
  const datasets = query.data.pages.flat()
  const selected = datasets.find(d => d.id === datasetId) ?? datasets[0]
  if (!selected) return <>
    <PageHeader title={title} actions={<Button variant="outline" disabled={query.isFetching} onClick={() => void query.refetch()}><RefreshCw />Refresh</Button>} />
    <div className="panel"><EmptyState icon={Database} title="No available datasets">A ready dataset within your account’s reporting scope is required to view this page.</EmptyState></div>
  </>
  const picker = <div className="flex min-w-0 flex-wrap items-center gap-2">
    <Select value={selected.id} aria-label="Reporting dataset" icon={Database}
      className="h-8 max-w-[min(75vw,21rem)] border-none bg-transparent text-body text-muted-foreground shadow-none hover:bg-muted sm:h-7"
      onChange={event => setDatasetId(event.target.value)}>
      {datasets.map(d => <option key={d.id} value={d.id}>{d.name} · v{d.version}</option>)}
    </Select>
    {query.hasNextPage && <Button variant="link" size="sm" disabled={query.isFetching} onClick={() => void query.fetchNextPage()}>Load more datasets</Button>}
  </div>
  return children(selected, picker)
}
