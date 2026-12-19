import { useState, type FormEvent } from 'react'
import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { z } from 'zod'
import { BookOpenText, Search } from 'lucide-react'
import { PageHeader } from '@/components/shell/page'
import { Button } from '@/components/ui/button'
import { Select, Textarea } from '@/components/ui/fields'
import { EmptyState, ErrorState, LoadingState } from '@/components/ui/states'
import { Status } from '@/components/ui/status'
import { getJson } from '@/lib/api'
import { askPolicy, decodeDocuments, type CopilotAnswer } from '@/lib/copilot'
import { useWorkspace } from '@/lib/workspace'
import { isObject } from '@/lib/data'

const tasks = [
  ['policy_qa', 'Policy question'], ['summarization', 'Summarize a policy'], ['comparison', 'Compare two policies'],
  ['gap_analysis', 'Review a possible compliance gap'], ['draft_finding', 'Draft an audit finding'],
  ['control_recommendation', 'Recommend controls'], ['mitigation_suggestion', 'Suggest risk mitigation'],
]

function ResponsePanel({ answer }: { answer: CopilotAnswer }) {
  return <article aria-label="Copilot response" className="panel scroll-mt-20 space-y-4 p-panel">
    <div className="flex flex-wrap items-center gap-2">
      <Status tone={answer.status === 'answered' ? 'success' : 'warning'}>{answer.status === 'answered' ? 'Evidence found' :
        answer.status === 'retrieval_only' ? 'Source excerpts' :
        ['insufficient_evidence', 'abstained'].includes(answer.status) ? 'Insufficient evidence' : 'Answer unavailable'}</Status>
      <Status tone="info">{answer.mode === 'offline_retrieval' ? 'Offline retrieval' : 'AI-assisted · review required'}</Status>
      <p className="text-caption text-muted-foreground">{answer.external_called ? 'External provider response received' : answer.external_request_attempted ? 'External request attempted without a response' : 'No external model call'}</p>
    </div>
    {answer.status === 'retrieval_only' ?
      <p className="leading-6">Open a source below to check its wording and context. The search returned excerpts only.</p> :
      <p className="leading-6 whitespace-pre-wrap">{answer.answer}</p>}
    {answer.uncertainty.map((item, i) => <p className="text-body text-muted-foreground" key={i}>{item}</p>)}
    {answer.citations.length > 0 && <h2>Supporting sources</h2>}
    {answer.citations.map(item => <details key={item.id} className="rounded-md border p-3 text-body">
      <summary className="cursor-pointer font-medium">[{item.id}] {item.title} · v{item.version} · page {item.page}{item.section ? ' · ' + item.section : ''}</summary>
      <blockquote className="mt-3 leading-6 whitespace-pre-wrap">{item.excerpt}</blockquote>
    </details>)}
    {!answer.citations.length && <p className="text-body text-muted-foreground">No supporting document excerpts were returned. Do not treat this response as a verified policy conclusion.</p>}
  </article>
}

export function CopilotPage() {
  const { user } = useWorkspace()
  const cache = useQueryClient()
  const [question, setQuestion] = useState('')
  const [facts, setFacts] = useState('')
  const [task, setTask] = useState('policy_qa')
  const [external, setExternal] = useState(false)
  const [selected, setSelected] = useState<string[]>([])
  const [conversationId, setConversationId] = useState('')
  const [formError, setFormError] = useState('')
  const conversations = useQuery({ queryKey: ['copilot-conversations', user.id], queryFn: async ({ signal }) => {
    const data = await getJson('/api/v1/copilot/conversations?limit=50&offset=0', signal)
    if (!Array.isArray(data) || !data.every(item => item && typeof item === 'object' && typeof item.id === 'string')) throw new Error('Invalid conversation list.')
    return data as { id: string; created_at: string }[]
  } })
  const history = useQuery({ queryKey: ['copilot-history', conversationId], enabled: !!conversationId,
    queryFn: async ({ signal }) => getJson(`/api/v1/copilot/conversations/${conversationId}?limit=50&offset=0`, signal) })
  const policies = useInfiniteQuery({
    queryKey: ['authorized-policies', user.id],
    initialPageParam: 0,
    queryFn: async ({ signal, pageParam }) => decodeDocuments(await getJson(
      `/api/v1/copilot/documents?limit=100&offset=${pageParam}`, signal)),
    getNextPageParam: (last, pages) => last.length === 100 ? pages.length * 100 : undefined,
    gcTime: 0,
  })
  const documents = policies.data?.pages.flat() ?? []
  const ask = useMutation({
    mutationFn: () => askPolicy(question.trim(), task, selected, external, facts.trim(), conversationId || undefined),
    onSettled: () => setExternal(false),
    onSuccess: answer => { if (answer.conversation_id) setConversationId(answer.conversation_id)
      void cache.invalidateQueries({ queryKey: ['copilot-conversations', user.id] })
      void cache.invalidateQueries({ queryKey: ['copilot-history', answer.conversation_id] }) },
    gcTime: 0,
  })
  const selectionError = task === 'comparison' && selected.length !== 2 ? 'Select exactly two published policies.'
    : task === 'summarization' && !selected.length ? 'Select at least one published policy.' : ''
  function changeConversation(id: string) {
    setConversationId(id)
    setQuestion('')
    setFacts('')
    setTask('policy_qa')
    setSelected([])
    setExternal(false)
    setFormError('')
    ask.reset()
  }
  function submit(event: FormEvent) {
    event.preventDefault()
    const checked = z.object({ question: z.string().trim().min(1).max(2000), facts: z.string().max(2000),
      document_ids: z.array(z.uuid()).max(10) }).safeParse({ question, facts, document_ids: selected })
    if (!checked.success) { setFormError(checked.error.issues[0].message); return }
    setFormError('')
    if (!selectionError && !ask.isPending) ask.mutate()
  }
  return <>
    <PageHeader title="Compliance Copilot">Search authorized policies and inspect the cited excerpts. Recommendations require human review.</PageHeader>
    <section className="panel p-panel"><div className="flex flex-wrap items-center justify-between gap-2"><h2>Conversation history</h2>
      <Button variant="outline" size="sm" disabled={ask.isPending} onClick={() => changeConversation('')}>New conversation</Button></div>
      {conversations.isPending ? <LoadingState /> : conversations.isError ? <ErrorState message={conversations.error.message} retry={() => void conversations.refetch()} /> :
        <div className="mt-3 flex flex-wrap gap-2">{conversations.data.map(item => <Button key={item.id} type="button"
          variant={conversationId === item.id ? 'default' : 'outline'} size="sm" disabled={ask.isPending} onClick={() => changeConversation(item.id)}>
          {new Date(item.created_at).toLocaleDateString()}</Button>)}
          {!conversations.data.length && <p className="text-body text-muted-foreground">No conversations yet.</p>}</div>}
      {conversationId && (history.isPending ? <LoadingState /> : history.isError ? <ErrorState message={history.error.message} retry={() => void history.refetch()} /> :
        Array.isArray(history.data) ? <div className="mt-4 max-h-72 space-y-3 overflow-auto text-body">{history.data.map((turn, index) =>
          <article key={index} className="rounded-md border p-3">{turn && typeof turn === 'object' && 'redacted' in turn && turn.redacted ?
            <p>Source access changed. This turn is unavailable.</p> : <><p className="font-medium">{'question' in (turn ?? {}) ? String(turn.question) : 'Question unavailable'}</p>
              <p className="mt-2 whitespace-pre-wrap">{'response' in (turn ?? {}) && isObject(turn.response) && typeof turn.response.answer === 'string' ?
                turn.response.answer : 'Response unavailable'}</p>
              {'response' in (turn ?? {}) && isObject(turn.response) && Array.isArray(turn.response.citations) &&
                <p className="mt-2 text-caption text-muted-foreground">{turn.response.citations.length} cited sources</p>}</>}</article>)}</div> :
          <ErrorState message="Invalid conversation history." />)}
    </section>
    <form onSubmit={submit} className="grid items-start gap-gutter min-[850px]:grid-cols-[minmax(0,1fr)_minmax(260px,0.6fr)]">
      <fieldset disabled={ask.isPending} className="panel flex flex-col gap-4 p-panel text-body">
        <legend className="sr-only">Policy research</legend>
        <label className="flex flex-col gap-1.5 font-medium">Research task
          <Select value={task} onChange={event => setTask(event.target.value)}>
            {tasks.map(([value, name]) => <option key={value} value={value}>{name}</option>)}
          </Select>
        </label>
        <label className="flex flex-col gap-1.5 font-medium">Question
          <Textarea required maxLength={2000} value={question} onChange={event => setQuestion(event.target.value)} className="font-normal" />
        </label>
        <label className="flex flex-col gap-1.5 font-medium">Observed facts (optional)
          <Textarea maxLength={2000} value={facts} onChange={event => setFacts(event.target.value)} className="min-h-20 font-normal" />
          <span className="font-normal text-muted-foreground">Use synthetic facts. Exclude credentials, personal details and account numbers.</span>
        </label>
        <label className="flex items-start gap-3 border-t pt-4">
          <input type="checkbox" name="external" className="mt-0.5 size-4 shrink-0" checked={external} onChange={event => setExternal(event.target.checked)} />
          Allow the configured external provider to process this question and approved excerpts. Restricted documents stay local.
        </label>
        {!external && <p className="text-muted-foreground">Offline retrieval returns excerpts only. It cannot generate findings, comparisons or recommendations.</p>}
        {selectionError && <p className="text-warning" role="status">{selectionError}</p>}
        {formError && <p className="text-danger" role="alert">{formError}</p>}
        <Button type="submit" disabled={!!selectionError || !question.trim() || ask.isPending} className="self-start">
          <Search />{ask.isPending ? 'Reviewing evidence…' : 'Find policy evidence'}
        </Button>
      </fieldset>
      <section className="panel p-panel">
        <h2 className="flex items-center gap-2"><BookOpenText size={18} aria-hidden className="text-accent" />Source policies</h2>
        <p className="mt-2 mb-3 text-body text-muted-foreground">Choose up to ten policies to narrow the search. Leave the list clear to search all authorized sources.</p>
        {policies.isError ? <ErrorState message={policies.error.message} retry={() => void policies.refetch()} /> :
          policies.isPending ? <LoadingState label="Loading authorized policies" /> :
          documents.length === 0 ? <EmptyState title="No available policies" /> :
            <div className="max-h-[45dvh] divide-y overflow-auto">
              {documents.map(doc => <label key={doc.id} className="flex min-h-11 items-start gap-3 px-1 py-3 text-body">
                <input type="checkbox" className="mt-0.5 size-4 shrink-0" name="document" value={doc.id}
                  disabled={ask.isPending || doc.status !== 'published' || (!selected.includes(doc.id) && selected.length >= 10)}
                  checked={selected.includes(doc.id)} onChange={event => {
                    const checked = event.target.checked
                    setSelected(values => checked ? [...values, doc.id] : values.filter(id => id !== doc.id))
                  }} />
                <span className="wrap-anywhere">{doc.title} · v{doc.version}{doc.status !== 'published' ? ' · unavailable' : ''}</span>
              </label>)}
            </div>}
        {policies.hasNextPage && <Button variant="link" disabled={policies.isFetching} onClick={() => void policies.fetchNextPage()}>Load more policies</Button>}
      </section>
    </form>
    {ask.error && <ErrorState message={ask.error.message} />}
    {ask.data && <ResponsePanel answer={ask.data} />}
  </>
}
