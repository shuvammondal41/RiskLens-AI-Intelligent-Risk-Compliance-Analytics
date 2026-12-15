import { useSyncExternalStore } from 'react'

type Theme = 'light' | 'dark'
interface Preferences { theme: Theme; collapsed: boolean }

function read(key: string) {
  try { return localStorage.getItem('risklens.' + key) } catch { return null }
}
let current: Preferences = {
  theme: read('theme') === 'dark' ? 'dark' : 'light',
  collapsed: read('collapsed') === 'true',
}
const subscribers = new Set<() => void>()
function subscribe(listener: () => void) {
  subscribers.add(listener)
  return () => { subscribers.delete(listener) }
}
function applyTheme() {
  document.documentElement.classList.toggle('dark', current.theme === 'dark')
}
applyTheme()
export function usePreferences() {
  return useSyncExternalStore(subscribe, () => current)
}
export function updatePreferences(settings: Partial<Preferences>) {
  current = { ...current, ...settings }
  applyTheme()
  for (const [key, value] of Object.entries(settings)) {
    try { localStorage.setItem('risklens.' + key, String(value)) } catch { /* Session-only preferences. */ }
  }
  subscribers.forEach(notify => notify())
}
