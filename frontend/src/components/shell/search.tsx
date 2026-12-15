import { useId, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Dialog } from '@/components/ui/overlay'
import { Input } from '@/components/ui/fields'
import { cn } from '@/lib/utils'
import type { Destination } from '@/lib/navigation'

export function WorkspaceSearch({ items, close }: { items: Destination[]; close: () => void }) {
  const navigate = useNavigate()
  const id = useId()
  const [search, setSearch] = useState('')
  const [index, setIndex] = useState(0)
  const matches = items.filter(item => (item.group + ' ' + item.title).toLowerCase().includes(search.trim().toLowerCase()))
  const select = (item: Destination) => {
    close()
    void navigate(item.path)
  }
  const move = (delta: number) => {
    const next = (index + delta + matches.length) % matches.length
    setIndex(next)
    document.getElementById(id + next)?.scrollIntoView?.({ block: 'nearest' })
  }
  return <Dialog open onOpenChange={open => { if (!open) close() }} title="Search workspace">
    <Input data-initial-focus aria-label="Search pages" placeholder="Find a page or section…" value={search}
      role="combobox" aria-expanded aria-autocomplete="list" aria-controls={id}
      aria-activedescendant={matches.length ? id + index : undefined}
      onChange={event => { setIndex(0); setSearch(event.target.value) }}
      onKeyDown={event => {
        if (!matches.length || event.nativeEvent.isComposing) return
        if (event.key === 'Enter') select(matches[index])
        if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
          event.preventDefault()
          move(event.key === 'ArrowDown' ? 1 : -1)
        }
      }} />
    <ul id={id} role="listbox" aria-label="Pages" className="mt-3 max-h-[40dvh] overflow-y-auto">
      {matches.map((item, i) => <li key={item.path} id={id + i} role="option" aria-selected={i === index}
        className={cn('flex min-h-11 cursor-pointer items-center gap-2.5 rounded-md px-3 py-2 text-body',
          i === index && 'bg-accent-soft text-accent')}
        onMouseMove={() => setIndex(i)} onClick={() => select(item)}>
        <item.icon aria-hidden size={17} />{item.title}<span className="ml-auto hidden text-caption text-muted-foreground sm:block">{item.group}</span>
      </li>)}
    </ul>
    {!matches.length && <p role="status" className="py-5 text-center text-body text-muted-foreground">No matching pages</p>}
  </Dialog>
}
