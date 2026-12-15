import { Slot } from '@radix-ui/react-slot'
import { cva, type VariantProps } from 'class-variance-authority'
import type { ComponentProps } from 'react'
import { cn } from '@/lib/utils'

const variants = cva(
  'inline-flex shrink-0 items-center justify-center gap-2 rounded-md text-body font-medium transition-colors disabled:pointer-events-none disabled:opacity-55 [&>svg]:size-4',
  {
    variants: {
      variant: {
        default: 'bg-primary text-primary-foreground shadow-xs hover:bg-primary-hover',
        outline: 'border bg-card text-foreground shadow-xs hover:bg-muted',
        ghost: 'text-muted-foreground hover:text-foreground hover:bg-muted',
        link: 'text-accent underline-offset-4 hover:underline',
      },
      size: {
        default: 'h-11 px-3.5 sm:h-9',
        sm: 'h-9 px-3 text-caption sm:h-8',
        lg: 'h-11 px-5 text-sm',
        icon: 'size-11 sm:size-9 [&>svg]:size-[18px]',
      },
    },
    defaultVariants: { variant: 'default', size: 'default' },
  },
)

export function Button({ className, variant, size, asChild = false, type = 'button', ...props }:
  ComponentProps<'button'> & VariantProps<typeof variants> & { asChild?: boolean }) {
  const Comp = asChild ? Slot : 'button'
  return <Comp data-slot="button" type={asChild ? undefined : type}
    className={cn(variants({ variant, size, className }))} {...props} />
}
