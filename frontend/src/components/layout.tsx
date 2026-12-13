import { NavLink, Outlet } from 'react-router-dom'

export function Layout() {
  return <div className="min-h-screen bg-background text-foreground md:grid md:grid-cols-[240px_1fr]">
    <a href="#main" className="skip-link">Skip to content</a>
    <aside className="bg-[#18344b] text-white px-6 py-8 md:min-h-screen">
      <div className="flex items-center gap-3">
        <span aria-hidden="true" className="grid size-9 place-items-center rounded-lg border border-white/40 font-semibold">R</span>
        <span className="text-xl font-semibold tracking-tight">RiskLens AI</span>
      </div>
      <p className="mt-4 text-sm leading-6 text-slate-300">Enterprise risk &amp;<br className="hidden md:block" /> compliance intelligence</p>
      <nav aria-label="Main navigation" className="mt-8 flex flex-wrap gap-2 md:flex-col">
        <NavLink to="/status" className="rounded-md bg-white/10 px-3 py-2.5 text-sm focus-visible:outline-2 focus-visible:outline-white">System status</NavLink>
        <NavLink to="/copilot" className="px-3 py-2.5 text-sm">Compliance Copilot</NavLink>
        <NavLink to="/sign-in" className="px-3 py-2.5 text-sm">Account access</NavLink>
        <a href="http://localhost:8000/docs" className="px-3 py-2.5 text-sm text-slate-200 underline-offset-4 hover:underline">API documentation</a>
      </nav>
      <p className="mt-10 text-xs leading-5 text-slate-300">Development environment<br />Independent portfolio project</p>
    </aside>
    <div>
      <header className="border-b border-border px-6 py-5 text-sm text-muted-foreground md:px-12">RiskLens AI workspace</header>
      <main id="main" className="mx-auto max-w-5xl px-6 py-10 md:px-12 md:py-16"><Outlet /></main>
    </div>
  </div>
}
