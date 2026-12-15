import * as Menu from '@radix-ui/react-dropdown-menu'
import {
  Activity, ChevronDown, ChevronRight, LogOut, Menu as MenuIcon, PanelLeftClose,
  PanelLeftOpen, Search, Settings2, UserRound,
} from 'lucide-react'
import { useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Dialog } from '@/components/ui/overlay'
import { Status } from '@/components/ui/status'
import { logout, roleNames, type Identity } from '@/lib/auth'
import { updatePreferences, usePreferences } from '@/lib/preferences'
import { ThemeToggle } from './theme-toggle'

function AccountMenu({ user }: { user: Identity }) {
  const [profile, setProfile] = useState(false)
  const trigger = useRef<HTMLButtonElement>(null)
  const initials = user.display_name.trim().split(/\s+/).slice(0, 2).map(part => part[0]).join('').toUpperCase()
  return <>
    <Menu.Root>
      <Menu.Trigger asChild ref={trigger}>
        <button type="button" className="flex min-h-11 min-w-11 items-center justify-center gap-2.5 rounded-md hover:bg-muted/60 sm:px-1">
          <span className="sr-only">Account menu </span>
          <span className="grid size-[34px] shrink-0 place-items-center rounded-full bg-[#dce9ff] text-body font-semibold text-[#204d9e] dark:bg-blue-900 dark:text-blue-100">{initials}</span>
          <span className="hidden max-w-40 text-left xl:block">
            <span className="block truncate text-body font-semibold leading-4">{user.display_name}</span>
            <span className="mt-0.5 block text-caption text-muted-foreground">{roleNames[user.role]}</span>
          </span>
          <ChevronDown className="hidden size-4 text-muted-foreground sm:block" aria-hidden />
        </button>
      </Menu.Trigger>
      <Menu.Portal>
        <Menu.Content align="end" sideOffset={9} collisionPadding={12} className="panel z-40 w-64 p-1.5 shadow-lg">
          <Menu.Label className="px-3 py-2">
            <span className="block truncate font-semibold">{user.display_name}</span>
            <span className="text-caption text-muted-foreground">{roleNames[user.role]}</span>
          </Menu.Label>
          <Menu.Separator className="my-1 h-px bg-border" />
          <Menu.Item className="menu-item" onSelect={() => setProfile(true)}><UserRound aria-hidden />My profile</Menu.Item>
          <Menu.Item className="menu-item" asChild><Link to="/settings"><Settings2 aria-hidden />Settings</Link></Menu.Item>
          <Menu.Item className="menu-item" asChild><Link to="/status"><Activity aria-hidden />System status</Link></Menu.Item>
          <Menu.Separator className="my-1 h-px bg-border" />
          <Menu.Item className="menu-item text-danger" onSelect={() => { void logout().catch(() => undefined) }}>
            <LogOut aria-hidden className="!text-danger" />Sign out
          </Menu.Item>
        </Menu.Content>
      </Menu.Portal>
    </Menu.Root>
    <Dialog title="My profile" open={profile} onOpenChange={setProfile} returnFocus={trigger}>
      <dl className="space-y-4 text-body">
        <div><dt className="text-muted-foreground">Account</dt><dd className="mt-1 font-medium">{user.display_name}</dd></div>
        <div><dt className="text-muted-foreground">Access role</dt><dd className="mt-1"><Status tone="info">{roleNames[user.role]}</Status></dd></div>
        <div><dt className="text-muted-foreground">Department scope</dt><dd className="mt-1">{user.department_name ?? (user.department_id ? 'Assigned department' : 'Organization-wide')}</dd></div>
        {user.is_demo && <div><dt className="text-muted-foreground">Account type</dt><dd className="mt-1">Synthetic demonstration</dd></div>}
      </dl>
    </Dialog>
  </>
}

export function Header({ user, current, openNav, openSearch }: {
  user: Identity; current: { group: string; title: string }; openNav: () => void; openSearch: () => void
}) {
  const { collapsed } = usePreferences()
  const toggleLabel = collapsed ? 'Expand sidebar' : 'Collapse sidebar'
  return <header className="sticky top-0 z-20 flex h-16 items-center justify-between gap-3 border-b bg-card px-3 sm:px-page">
    <div className="flex min-w-0 items-center gap-2">
      <Button variant="ghost" size="icon" className="-ml-2 hidden lg:inline-flex" aria-label={toggleLabel}
        title={toggleLabel} aria-expanded={!collapsed} aria-controls="desktop-nav"
        onClick={() => updatePreferences({ collapsed: !collapsed })}>
        {collapsed ? <PanelLeftOpen /> : <PanelLeftClose />}
      </Button>
      <Button variant="ghost" size="icon" className="-ml-1 lg:hidden" aria-label="Open navigation" aria-haspopup="dialog" onClick={openNav}><MenuIcon /></Button>
      <span className="mx-1 hidden h-5 w-px shrink-0 bg-border sm:block" />
      <nav aria-label="Breadcrumbs" className="min-w-0">
        <ol className="flex items-center gap-2 text-body">
          <li className="hidden shrink-0 text-muted-foreground md:block">{current.group}</li>
          <li aria-hidden className="hidden text-muted-foreground md:block"><ChevronRight size={14} /></li>
          <li aria-current="page" className="truncate font-medium">{current.title}</li>
        </ol>
      </nav>
    </div>
    <div className="flex shrink-0 items-center gap-0.5 sm:gap-2.5">
      <button type="button" aria-haspopup="dialog" aria-keyshortcuts="Control+k Meta+k" onClick={openSearch}
        className="flex size-11 items-center justify-center gap-2 rounded-md text-body text-muted-foreground hover:bg-muted md:h-9 md:w-52 md:justify-start md:border md:bg-subtle md:px-3 xl:w-64">
        <Search size={17} aria-hidden /><span className="sr-only md:not-sr-only">Search workspace</span>
        <kbd className="ml-auto hidden rounded border bg-card px-1.5 font-sans text-[11px] xl:inline">{/Mac|iPhone/.test(navigator.platform) ? '⌘ K' : 'Ctrl K'}</kbd>
      </button>
      <ThemeToggle />
      <span className="mx-1 hidden h-6 w-px bg-border sm:block" />
      <AccountMenu user={user} />
    </div>
  </header>
}
