import { createRoot } from 'react-dom/client'
import { LockKeyhole, ShieldCheck } from 'lucide-react'
import { Dashboard, Transactions } from './ledger'
import { Audit, Controls, Evaluation } from './reviews'
import './portfolio.css'

const pages = [
  { path: '/', name: 'Overview', view: Dashboard },
  { path: '/transactions', name: 'Transactions', view: Transactions },
  { path: '/controls', name: 'Controls', view: Controls },
  { path: '/evaluation', name: 'AI results', view: Evaluation },
  { path: '/audit', name: 'Audit', view: Audit },
]
const current = pages.find((p) => p.path === (location.pathname.replace(/\/$/, '') || '/'))
createRoot(document.getElementById('root')!).render(
  <>
    <header className="bg-sidebar text-white">
      <div className="shell flex min-h-18 flex-wrap items-center justify-between gap-x-4 pt-3 min-[851px]:pt-0">
        <a className="flex items-center gap-2 text-lg font-semibold tracking-tight" href="/">
          <ShieldCheck color="#65e2c7" />
          RiskLens AI
        </a>
        <nav className="portfolio-nav">
          {pages.map((p) => (
            <a key={p.path} href={p.path} aria-current={p === current ? 'page' : undefined}>
              {p.name}
            </a>
          ))}
        </nav>
        <span className="flex items-center gap-1.5 text-caption font-medium text-teal-200">
          <LockKeyhole size={14} />
          Read-only demo
        </span>
      </div>
    </header>
    <main className="shell space-y-gutter py-7">
      <div className="text-caption font-semibold tracking-widest text-accent uppercase">
        Synthetic portfolio demonstration · 2025
      </div>
      {current ? (
        <current.view />
      ) : (
        <>
          <h1>Page unavailable</h1>
          <a href="/" className="text-link">
            Return to overview
          </a>
        </>
      )}
      <footer className="border-t pt-5 text-caption text-muted-foreground">
        RiskLens AI · Synthetic records only · No account access or live data · Production release on hold
      </footer>
    </main>
  </>,
)
