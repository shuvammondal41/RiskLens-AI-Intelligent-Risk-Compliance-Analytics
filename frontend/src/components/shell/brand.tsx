import { cn } from '@/lib/utils'

export function Brand({ compact = false, inverse = true }: { compact?: boolean; inverse?: boolean }) {
  return <span className="inline-flex shrink-0 items-center gap-2.5 text-[21px] font-semibold tracking-[-0.7px]">
    <img src="/risklens.svg" width="32" height="35" alt="" />
    <span className={cn(compact && 'sr-only', inverse && 'text-white')}>RiskLens <span className={inverse ? 'text-[#76acff]' : 'text-accent'}>AI</span></span>
  </span>
}
