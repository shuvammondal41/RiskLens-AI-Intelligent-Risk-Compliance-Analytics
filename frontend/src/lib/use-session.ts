import { useEffect, useSyncExternalStore } from 'react'
import { ensureFresh, getSession, initializeSession, subscribe } from './auth'

export function useSession() {
  return useSyncExternalStore(subscribe, getSession)
}

export function useSessionLifecycle() {
  useEffect(() => {
    void initializeSession()
    const check = () => {
      if (document.visibilityState !== 'hidden' && getSession().state === 'active') {
        void ensureFresh().catch(() => undefined) // The auth store publishes any failure.
      }
    }
    const interval = window.setInterval(check, 5000)
    document.addEventListener('visibilitychange', check)
    window.addEventListener('focus', check)
    return () => {
      window.clearInterval(interval)
      document.removeEventListener('visibilitychange', check)
      window.removeEventListener('focus', check)
    }
  }, [])
}
