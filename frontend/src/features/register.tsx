import { ArrowRight } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { RecordsTable } from '@/components/records-table'
import { Button } from '@/components/ui/button'
import { EmptyState, ErrorState, LoadingState } from '@/components/ui/states'
import { getJson } from '@/lib/api'
import { catalog, decodeRecords, listPath } from '@/lib/catalog-data'
import { useWorkspace } from '@/lib/workspace'

export function RegisterPreview({ dataset, asOf }: { dataset: string; asOf: string }) {
  const { user } = useWorkspace()
  const def = catalog['/risks']
  const rows = useQuery({
    queryKey: ['register-preview', user.id, dataset, asOf],
    queryFn: async ({ signal }) => decodeRecords(def, await getJson(listPath(def, dataset, 0, asOf, 5), signal)),
  })
  if (rows.isError) return <ErrorState message={rows.error.message} retry={() => void rows.refetch()} />
  if (rows.isPending) return <LoadingState label="Loading risk register" />
  return <section className="panel overflow-hidden">
    <div className="flex flex-wrap items-center justify-between gap-2 px-panel py-3.5">
      <h2>Risk register</h2>
      <Button asChild variant="link" size="sm" className="px-0"><Link to="/risks">View register<ArrowRight /></Link></Button>
    </div>
    {rows.data.length ? <RecordsTable def={def} data={rows.data} caption="Risk register" sortable={false} /> :
      <EmptyState title="No registered risks">There are no entries in the selected reporting scope.</EmptyState>}
  </section>
}
