import * as DialogPrimitive from '@radix-ui/react-dialog'
import { X } from 'lucide-react'
import { useRef, type ReactNode, type RefObject } from 'react'
import { cn } from '@/lib/utils'
import { Button } from './button'

type OverlayProps = {
  open: boolean
  onOpenChange: (open: boolean) => void
  title: string
  description?: string
  children: ReactNode
  className?: string
  navigation?: boolean
  returnFocus?: RefObject<HTMLElement | null>
}

function Overlay({ open, onOpenChange, title, description, children, className, navigation, side, returnFocus }:
  OverlayProps & { side?: 'left' | 'right' }) {
  const opener = useRef<HTMLElement | null>(null)
  return <DialogPrimitive.Root open={open} onOpenChange={onOpenChange}>
    <DialogPrimitive.Portal>
      <DialogPrimitive.Overlay className="fixed inset-0 z-40 bg-[#07142b]/50" />
      <DialogPrimitive.Content
        onOpenAutoFocus={event => {
          opener.current = returnFocus?.current ?? (document.activeElement instanceof HTMLElement ? document.activeElement : null)
          const initial = (event.target as HTMLElement).querySelector<HTMLElement>('[data-initial-focus]')
          if (initial) {
            event.preventDefault()
            initial.focus()
          }
        }}
        onCloseAutoFocus={event => {
          if (opener.current?.isConnected) {
            event.preventDefault()
            opener.current.focus()
          }
        }}
        {...(description ? {} : { 'aria-describedby': undefined })}
        className={cn('fixed z-50 flex flex-col overflow-hidden bg-card text-foreground shadow-xl outline-none',
          side ? 'inset-y-0 w-full max-w-md' : 'top-[14dvh] left-1/2 max-h-[80dvh] w-[min(92vw,32rem)] -translate-x-1/2 rounded-xl border',
          side === 'left' && 'left-0', side === 'right' && 'right-0', navigation && 'max-w-[min(88vw,18rem)] bg-sidebar', className)}>
        <div className={cn('flex shrink-0 items-start justify-between gap-3 border-b p-5', navigation && 'sr-only')}>
          <div>
            <DialogPrimitive.Title className="text-base font-semibold">{title}</DialogPrimitive.Title>
            {description && <DialogPrimitive.Description className="mt-1 text-body text-muted-foreground">{description}</DialogPrimitive.Description>}
          </div>
          {!navigation && <DialogPrimitive.Close asChild><Button variant="ghost" size="icon" aria-label="Close" className="-m-2"><X /></Button></DialogPrimitive.Close>}
        </div>
        <div tabIndex={navigation ? undefined : 0}
          className={cn('min-h-0 flex-1 overflow-y-auto overscroll-contain p-5 focus-visible:outline-offset-[-2px]', navigation && 'flex p-0')}>
          {children}
        </div>
      </DialogPrimitive.Content>
    </DialogPrimitive.Portal>
  </DialogPrimitive.Root>
}

export function Dialog(props: OverlayProps) { return <Overlay {...props} /> }
export function Drawer(props: OverlayProps) { return <Overlay {...props} side={props.navigation ? 'left' : 'right'} /> }
