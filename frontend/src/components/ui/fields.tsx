import { ChevronDown, type LucideIcon } from 'lucide-react'
import { useId, type ComponentProps } from 'react'
import { cn } from '@/lib/utils'

const field = 'w-full min-w-0 rounded-md border border-input bg-card px-3 text-base text-foreground shadow-xs placeholder:text-muted-foreground disabled:opacity-60 focus-visible:border-ring focus-visible:outline-offset-1 sm:text-body'
export function Input({ className, ...props }: ComponentProps<'input'>) {
  return <input id={useId()} data-slot="input" className={cn(field, 'h-11 sm:h-9', className)} {...props} />
}
export function Textarea({ className, ...props }: ComponentProps<'textarea'>) {
  return <textarea id={useId()} data-slot="textarea" className={cn(field, 'min-h-24 py-2.5', className)} {...props} />
}

export function Select({ className, icon: Icon, ...props }: ComponentProps<'select'> & { icon?: LucideIcon }) {
  return <span className="relative inline-flex min-w-0 max-w-full items-center">
    {Icon && <Icon aria-hidden className="pointer-events-none absolute left-3 size-4 text-muted-foreground" />}
    <select id={useId()} data-slot="select" className={cn(field, 'h-11 cursor-pointer appearance-none truncate pr-9 font-medium sm:h-9', Icon && 'pl-9', className)} {...props} />
    <ChevronDown aria-hidden className="pointer-events-none absolute right-3 size-3.5 text-muted-foreground" />
  </span>
}
