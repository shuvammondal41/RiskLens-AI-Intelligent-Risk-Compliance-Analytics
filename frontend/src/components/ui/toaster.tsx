import { useEffect, useState } from 'react'
import { CircleAlert, CircleCheck, X } from 'lucide-react'
import type { Notice } from '@/lib/toast'
import { Button } from './button'

export function Toaster() {
  const [notice, setNotice] = useState<Notice>()
  useEffect(() => {
    const show = (event: Event) => setNotice((event as CustomEvent<Notice>).detail)
    const clear = () => setNotice(undefined)
    window.addEventListener('risklens-notice', show)
    window.addEventListener('risklens-auth-changed', clear)
    return () => {
      window.removeEventListener('risklens-notice', show)
      window.removeEventListener('risklens-auth-changed', clear)
    }
  }, [])
  useEffect(() => {
    if (!notice) return
    const timer = window.setTimeout(() => setNotice(undefined), 6500)
    return () => window.clearTimeout(timer)
  }, [notice])
  return <div className="fixed right-4 bottom-4 z-[70] max-w-[calc(100vw-2rem)]" aria-live="polite" aria-atomic>
    {notice && <div className="panel flex items-center gap-3 px-4 py-2 text-body shadow-lg">
      {notice.tone === 'error' ? <CircleAlert aria-hidden className="size-5 text-danger" /> : <CircleCheck aria-hidden className="size-5 text-success" />}
      <p>{notice.message}</p><Button variant="ghost" size="icon" aria-label="Dismiss notification" onClick={() => setNotice(undefined)}><X /></Button>
    </div>}
  </div>
}
