import type { ReactNode } from 'react'
import { cn } from '@/lib/utils'

const tones = {
  neutral: 'bg-muted text-muted-foreground', info: 'bg-accent-soft text-accent',
  success: 'bg-success-soft text-success', warning: 'bg-warning-soft text-warning',
  high: 'bg-high-soft text-high', danger: 'bg-danger-soft text-danger',
}
export type Tone = keyof typeof tones

export function Status({ tone = 'neutral', children }: { tone?: Tone; children: ReactNode }) {
  return <span className={cn('inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-caption leading-[18px] font-medium whitespace-nowrap', tones[tone])}>
    <span aria-hidden className="size-1.5 shrink-0 rounded-full bg-current" />{children}
  </span>
}
