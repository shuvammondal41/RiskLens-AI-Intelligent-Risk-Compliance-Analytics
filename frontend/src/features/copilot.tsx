import { useEffect, useRef, useState, type FormEvent } from 'react'
import { useMutation } from '@tanstack/react-query'
import { getJson } from '@/lib/api'
import { askPolicy, decodeDocuments, type CopilotAnswer, type PolicyDocument } from '@/lib/copilot'

const tasks = [
  ['policy_qa', 'Policy question'], ['summarization', 'Summarize a policy'], ['comparison', 'Compare two policies'],
  ['gap_analysis', 'Review a possible compliance gap'], ['draft_finding', 'Draft an audit finding'],
  ['control_recommendation', 'Recommend controls'], ['mitigation_suggestion', 'Suggest risk mitigation'],
]

export function CopilotPage() {
  const [question, setQuestion] = useState('')
  const [facts, setFacts] = useState('')
  const [task, setTask] = useState('policy_qa')
  const [external, setExternal] = useState(false)
  const [documents, setDocuments] = useState<PolicyDocument[]>([])
  const [selected, setSelected] = useState<string[]>([])
  const [answer, setAnswer] = useState<CopilotAnswer>()
  const [notice, setNotice] = useState('Sign in, then load the policies you are authorized to use.')
  const identityVersion = useRef(0)
  const ask = useMutation({ mutationFn: async () => {
    const version = identityVersion.current
    const result = await askPolicy(question, task, selected, external, facts)
    if (version !== identityVersion.current) throw new Error('Account changed. Submit the question again.')
    return result
  },
    onSuccess: setAnswer, onError: () => { setAnswer(undefined) } })
  useEffect(() => {
    const clear = () => { identityVersion.current += 1; setDocuments([]); setSelected([]); setAnswer(undefined); setFacts(''); setQuestion('') }
    window.addEventListener('risklens-auth-changed', clear)
    return () => { window.removeEventListener('risklens-auth-changed', clear) }
  }, [])
  async function load() {
    try { setDocuments(decodeDocuments(await getJson('/api/v1/copilot/documents'))); setNotice('Only authorized policies are listed. Select two for comparison.') }
    catch { setDocuments([]); setNotice('Policies unavailable. Check sign-in and backend connectivity.') }
  }
  function submit(event: FormEvent) { event.preventDefault(); setAnswer(undefined); ask.mutate() }
  return <section className="space-y-7">
    <div><p className="text-sm text-muted-foreground">Evidence-led policy research</p><h1 className="mt-2 text-3xl font-semibold">Compliance Copilot</h1></div>
    <p className="max-w-3xl text-muted-foreground">Explore policies and review cited source excerpts. Generated findings and recommendations require human review. This portfolio uses synthetic data.</p>
    <div className="space-y-3 rounded-xl border p-5">
      <button type="button" className="underline" onClick={() => { void load() }}>Load authorized policies</button>
      <p className="text-sm" role="status">{notice}</p>
      {documents.map(doc => <label key={doc.id} className="flex items-center gap-3 text-sm">
        <input type="checkbox" disabled={doc.status !== 'published'} checked={selected.includes(doc.id)} onChange={event => {
          setSelected(values => event.target.checked ? [...values, doc.id] : values.filter(id => id !== doc.id))
        }} />{doc.title} · version {doc.version}{doc.status !== 'published' ? ' · awaiting indexing' : ''}
      </label>)}
    </div>
    <form onSubmit={submit} className="space-y-4">
      <label className="block">Research task<select className="mt-2 block w-full rounded border bg-background p-3" value={task} onChange={event => { setTask(event.target.value) }}>{tasks.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
      <label className="block">Question<textarea className="mt-2 block min-h-28 w-full rounded border bg-background p-3" required maxLength={2000} value={question} onChange={event => { setQuestion(event.target.value) }} /></label>
      <label className="block">Observed facts, if relevant<textarea className="mt-2 block w-full rounded border bg-background p-3" maxLength={2000} value={facts} onChange={event => { setFacts(event.target.value) }} /><span className="text-sm text-muted-foreground">Use synthetic facts. Exclude credentials, personal details and bank account numbers.</span></label>
      <label className="flex items-start gap-3 text-sm"><input className="mt-1" type="checkbox" checked={external} onChange={event => { setExternal(event.target.checked) }} /><span>Allow the configured external provider to process this question and approved policy excerpts. Restricted documents stay local.</span></label>
      {!external && <p className="text-sm text-muted-foreground">Offline retrieval returns excerpts only. It does not generate findings, comparisons or recommendations.</p>}
      <button disabled={ask.isPending} className="rounded bg-primary px-5 py-3 text-primary-foreground disabled:opacity-50">{ask.isPending ? 'Reviewing evidence…' : 'Find policy evidence'}</button>
    </form>
    {ask.error && <p role="alert">{ask.error.message}</p>}
    {answer && <article aria-label="Copilot response" className="space-y-5 rounded-xl border p-6">
      <p className="text-sm font-semibold">{answer.mode === 'offline_retrieval' ? 'Offline · retrieved excerpts' : 'AI-assisted · human review required'} · {answer.external_called ? 'External provider response received' : answer.external_request_attempted ? 'External request attempted; no response received' : 'No external model call'}</p>
      <p className="whitespace-pre-wrap">{answer.answer}</p>
      {answer.uncertainty.map((item, i) => <p className="text-sm text-muted-foreground" key={i}>{item}</p>)}
      <h2 className="text-xl font-semibold">Supporting sources</h2>
      {answer.citations.map(item => <details key={item.id} className="rounded border p-4"><summary className="cursor-pointer">[{item.id}] {item.title} · v{item.version} · page {item.page}{item.section ? ` · ${item.section}` : ''}</summary><blockquote className="mt-3 whitespace-pre-wrap text-sm">{item.excerpt}</blockquote></details>)}
    </article>}
  </section>
}
