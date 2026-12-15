import { Moon, Sun } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { updatePreferences, usePreferences } from '@/lib/preferences'

export function ThemeToggle() {
  const { theme } = usePreferences()
  const target = theme === 'light' ? 'dark' : 'light'
  const label = 'Switch to ' + target + ' theme'
  return <Button variant="ghost" size="icon" aria-label={label} title={label}
    onClick={() => updatePreferences({ theme: target })}>
    {theme === 'light' ? <Moon /> : <Sun />}
  </Button>
}
