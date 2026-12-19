import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { ErrorState, LoadingState } from '@/components/ui/states'
import { apiFetch } from '@/lib/auth'
import { useInfiniteQuery } from '@tanstack/react-query'
import { Select } from '@/components/ui/fields'
import { getJson } from '@/lib/api'
import { isObject } from '@/lib/data'
import { useWorkspace } from '@/lib/workspace'

function useEvidence(id: string) {
  return useInfiniteQuery({
    queryKey: ['finding-evidence', id],
    initialPageParam: 0,
    queryFn: async ({ signal, pageParam }) => {
      const page = await getJson(`/api/v1/audits/findings/${id}/evidence?limit=100&offset=${pageParam}`, signal)
      if (!Array.isArray(page) || !page.every(isObject)) throw new Error('Invalid evidence list.')
      return page
    },
    getNextPageParam: (last, pages) => last.length === 100 ? pages.length * 100 : undefined,
    select: data => data.pages.flat(),
  })
}

function MoreEvidence({ query }: { query: ReturnType<typeof useEvidence> }) {
  return query.hasNextPage && <Button type="button" variant="outline" disabled={query.isFetching}
    onClick={() => void query.fetchNextPage()}>Load more evidence</Button>
}

export function EvidenceSelect({ id, purpose, value, onChange }: {
  id: string; purpose: 'remediation' | 'validation'; value: string; onChange: (id: string) => void
}) {
  const query = useEvidence(id)
  const { user } = useWorkspace()
  if (query.isPending) return <p>Loading evidence…</p>
  if (query.isError) return <ErrorState message={query.error.message} retry={() => void query.refetch()} />
  const choices = Array.isArray(query.data) ? query.data.filter(isObject).filter(item =>
    item.kind === 'attachment' && isObject(item.metadata) && item.metadata.purpose === purpose
    && (purpose !== 'validation' || item.uploaded_by === user.id)) : []
  return <><label className="block">{purpose === 'validation' ? 'Closure evidence' : 'Completion evidence'}
    <Select value={value} onChange={event => onChange(event.target.value)}>
      <option value="">Select evidence</option>
      {choices.map(item => <option key={String(item.id)} value={String(item.id)}>{String(item.title)} · {String(item.at)}</option>)}
    </Select>
    {!choices.length && <span className="text-caption">Upload {purpose} evidence on the finding first.</span>}
  </label><MoreEvidence query={query} /></>
}

export function Evidence({ id }: { id: string }) {
  const [downloadError, setDownloadError] = useState('')
  const query = useEvidence(id)
  async function download(evidenceId: string) {
    try {
      const response = await apiFetch(`/api/v1/audits/findings/${id}/evidence/${evidenceId}/content`,
        { signal: AbortSignal.timeout(20_000) })
      if (!response.ok) throw new Error(`Evidence download returned HTTP ${response.status}.`)
      const url = URL.createObjectURL(await response.blob())
      const link = document.createElement('a')
      link.href = url
      link.download = `evidence-${evidenceId}`
      document.body.append(link)
      link.click()
      link.remove()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
      setDownloadError('')
    } catch (error) { setDownloadError(error instanceof Error ? error.message : 'Evidence download failed.') }
  }
  return <section className="border-t pt-4"><h3 className="font-semibold">Evidence</h3>
    {query.isPending ? <LoadingState /> : query.isError ? <ErrorState message={query.error.message} retry={() => void query.refetch()} /> :
      Array.isArray(query.data) && query.data.length ? <ul className="mt-2 space-y-2">{query.data.map((item, index) =>
        <li key={index} className="flex items-center justify-between gap-2 rounded-md border p-2">{isObject(item) ? `${String(item.title)} · ${String(item.kind)}` : 'Invalid evidence'}
          {isObject(item) && item.kind === 'attachment' && typeof item.id === 'string' && <Button variant="outline" size="sm" onClick={() => void download(String(item.id))}>Download</Button>}</li>)}</ul> :
        <p className="text-muted-foreground">No evidence attached.</p>}
    <MoreEvidence query={query} />
    {downloadError && <p role="alert" className="text-danger">{downloadError}</p>}
  </section>
}
