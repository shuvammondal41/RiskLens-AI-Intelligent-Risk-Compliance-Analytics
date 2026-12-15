import { useState, useSyncExternalStore } from 'react'
import {
  flexRender, getCoreRowModel, getSortedRowModel, useReactTable, type ColumnDef, type SortingState,
} from '@tanstack/react-table'
import { ArrowDown, ArrowUp, ArrowUpDown, ChevronRight } from 'lucide-react'
import { Button } from './button'
import { Select } from './fields'
import { cn } from '@/lib/utils'

const narrow = '(max-width: 639px)'
function watchWidth(notify: () => void) {
  const query = window.matchMedia(narrow)
  query.addEventListener('change', notify)
  return () => query.removeEventListener('change', notify)
}

export function DataTable<T extends object>({ data, columns, caption, getRowId, inspect }: {
  data: T[]
  columns: ColumnDef<T>[]
  caption: string
  getRowId: (row: T) => string
  inspect?: { label: (row: T) => string; open: (row: T) => void }
}) {
  const [sorting, setSorting] = useState<SortingState>([])
  const compact = useSyncExternalStore(watchWidth, () => window.matchMedia(narrow).matches)
  // Table v8 exposes mutable getters. Consume them here, never in a memoized child.
  // eslint-disable-next-line react-hooks/incompatible-library
  const table = useReactTable({
    data, columns, getRowId, getCoreRowModel: getCoreRowModel(), getSortedRowModel: getSortedRowModel(),
    state: { sorting }, onSortingChange: setSorting, enableMultiSort: false,
  })
  if (compact) {
    const sortable = table.getAllLeafColumns().filter(column => column.getCanSort())
    const current = sorting[0]
    return <>
      {sortable.length > 0 && <div className="flex items-center gap-1 border-t px-4 py-2">
        <Select aria-label="Sort this page by" value={current?.id ?? ''} className="border-transparent text-body shadow-none"
          onChange={event => setSorting(event.target.value ? [{ id: event.target.value, desc: false }] : [])}>
          <option value="">Default order</option>
          {sortable.map(column => <option key={column.id} value={column.id}>Sort by {String(column.columnDef.header)}</option>)}
        </Select>
        {current && <Button variant="ghost" size="icon" aria-label={current.desc ? 'Sort ascending' : 'Sort descending'}
          onClick={() => setSorting([{ ...current, desc: !current.desc }])}>
          {current.desc ? <ArrowDown /> : <ArrowUp />}
        </Button>}
      </div>}
      <ul aria-label={caption} className="divide-y border-t">
        {table.getRowModel().rows.map(row => {
          const cells = row.getVisibleCells()
          return <li key={row.id} className="flex items-center gap-1 px-4 py-3.5 text-body">
            <dl className="grid min-w-0 flex-1 grid-cols-2 gap-x-3 gap-y-2">
              {cells.map((cell, i) => <div key={cell.id} className={cn('min-w-0', (i === 0 || (inspect && i === 1) || (cells.length % 2 === 1 && i === cells.length - 1)) && 'col-span-2')}>
                <dt className={cn('text-caption text-muted-foreground', i < (inspect ? 2 : 1) && 'sr-only')}>{String(cell.column.columnDef.header)}</dt>
                <dd className={cn(i < 2 && 'font-medium')}>{flexRender(cell.column.columnDef.cell, cell.getContext())}</dd>
              </div>)}
            </dl>
            {inspect && <Button variant="ghost" size="icon" className="-mr-2" aria-label={inspect.label(row.original)} onClick={() => inspect.open(row.original)}><ChevronRight /></Button>}
          </li>
        })}
      </ul>
    </>
  }
  return <div className="relative overflow-x-auto focus-visible:outline-offset-[-2px]" role="region" aria-label={caption} tabIndex={0}>
    <table className="w-full border-collapse text-left text-body">
      <caption className="sr-only">{caption}</caption>
      <thead className="border-y bg-subtle text-caption text-muted-foreground">
        {table.getHeaderGroups().map(group => <tr key={group.id}>
          {group.headers.map(header => {
            const sorted = header.column.getIsSorted()
            const Sort = sorted === 'asc' ? ArrowUp : sorted === 'desc' ? ArrowDown : ArrowUpDown
            const heading = flexRender(header.column.columnDef.header, header.getContext())
            return <th key={header.id} scope="col" className="px-4 py-2.5 font-medium whitespace-nowrap first:pl-panel"
              aria-sort={sorted ? (sorted === 'asc' ? 'ascending' : 'descending') : undefined}>
              {header.column.getCanSort()
                ? <button type="button" className="-my-2 flex min-h-8 items-center gap-1.5 hover:text-foreground" onClick={header.column.getToggleSortingHandler()}>
                  {heading}<Sort aria-hidden className={cn('size-3.5', sorted && 'text-accent')} />
                </button> : heading}
            </th>
          })}
          {inspect && <th scope="col" className="w-12"><span className="sr-only">Details</span></th>}
        </tr>)}
      </thead>
      <tbody className="divide-y">
        {table.getRowModel().rows.map(row => <tr key={row.id} className="hover:bg-subtle focus-within:bg-subtle">
          {row.getVisibleCells().map(cell => <td key={cell.id} className="max-w-[30rem] min-w-32 px-4 py-3.5 align-middle first:pl-panel first:font-medium">
            {flexRender(cell.column.columnDef.cell, cell.getContext())}
          </td>)}
          {inspect && <td className="pr-3 text-right">
            <Button variant="ghost" size="icon" aria-label={inspect.label(row.original)} onClick={() => inspect.open(row.original)}><ChevronRight /></Button>
          </td>}
        </tr>)}
      </tbody>
    </table>
  </div>
}
