import { useQuery } from '@tanstack/react-query'
import { Activity, X } from 'lucide-react'
import { Link, NavLink } from 'react-router-dom'
import { getHealth } from '@/lib/api'
import { cn } from '@/lib/utils'
import { groups, type Destination } from '@/lib/navigation'
import { Brand } from './brand'

export function Sidebar({ items, compact = false, close }: {
  items: Destination[]; compact?: boolean; close?: () => void
}) {
  const health = useQuery({ queryKey: ['health'], queryFn: ({ signal }) => getHealth(signal), retry: false, refetchInterval: 60_000 })
  const healthText = health.isPending ? 'Checking API' : health.isError ? 'API unavailable' : 'API connected'
  return <div data-nav className="flex h-full w-full min-w-0 flex-col bg-sidebar text-white">
    <div className={cn('flex h-16 shrink-0 items-center border-b border-white/10 px-5', compact ? 'justify-center' : 'justify-between')}>
      <Link to="/" aria-label="RiskLens AI home" className="flex items-center rounded" onClick={close}><Brand compact={compact} /></Link>
      {close && <button type="button" onClick={close} className="-mr-2 grid size-11 place-items-center rounded-md hover:bg-white/10" aria-label="Close navigation"><X size={20} /></button>}
    </div>
    <nav id={close ? 'mobile-nav' : 'desktop-nav'} aria-label="Main navigation" className="side-scroll min-h-0 flex-1 overflow-y-auto overscroll-contain px-3 py-4">
      {groups.map(group => {
        const sections = items.filter(item => item.group === group)
        if (!sections.length) return null
        return <section key={group} aria-label={group} className={cn('nav-group mt-[17px] first:mt-0', compact && 'mt-2 border-t border-white/10 pt-2 first:border-0 first:pt-0')}>
          <h2 className={cn('mb-1.5 px-3 text-[10.5px] leading-4 font-semibold tracking-[0.11em] text-sidebar-muted uppercase', compact && 'sr-only')}>{group}</h2>
          <ul className="space-y-0.5">
            {sections.map(({ title, path, icon: Icon }) => <li key={path}>
              <NavLink end onClick={close} to={path} title={compact ? title : undefined}
                className={cn('nav-entry', compact && 'justify-center px-0')}>
                <Icon aria-hidden size={17} className="text-[#aabed8]" /><span className={compact ? 'sr-only' : undefined}>{title}</span>
              </NavLink>
            </li>)}
          </ul>
        </section>
      })}
    </nav>
    <Link to="/status" title={compact ? 'System status · ' + healthText : undefined} onClick={close}
      className={cn('flex min-h-13 shrink-0 items-center gap-2.5 border-t border-white/10 px-6 text-caption text-sidebar-foreground hover:bg-white/8', compact && 'justify-center px-0')}>
      {compact ? <Activity aria-hidden size={19} /> : <span aria-hidden className={cn('size-2 rounded-full', health.isPending ? 'bg-slate-400' : health.isError ? 'bg-amber-400' : 'bg-emerald-400')} />}
      <span className={compact ? 'sr-only' : undefined}>{healthText}<span className="sr-only"> · System status</span></span>
    </Link>
  </div>
}
