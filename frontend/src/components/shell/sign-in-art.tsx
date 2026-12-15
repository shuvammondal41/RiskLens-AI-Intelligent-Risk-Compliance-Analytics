import { ChartNoAxesColumn, FileCheck2, ScanSearch, Workflow } from 'lucide-react'

/** An original illustration of four connected workflows. No dashboard statistics. */
export function SignInArt() {
  return <svg viewBox="0 0 460 285" fill="none" aria-hidden className="mx-auto w-full max-w-[30rem]">
    <defs>
      <pattern id="grid" width="18" height="18" patternUnits="userSpaceOnUse">
        <circle cx="9" cy="9" r="1" fill="#37547b" />
      </pattern>
    </defs>
    <rect x="14" y="8" width="432" height="270" fill="url(#grid)" />
    <g stroke="#3d6aa5" strokeWidth="1.5" strokeLinejoin="round">
      <path d="M65 66h45l55 55M395 66h-45l-55 55M65 215h45l55-55M395 215h-45l-55-55" />
      <path d="M76 141h308M230 30v230" strokeDasharray="3 5" />
      <circle cx="230" cy="141" r="112" strokeDasharray="2 6" />
      <circle cx="230" cy="141" r="92" fill="#0f2444" />
      <circle cx="230" cy="141" r="78" fill="#112d55" stroke="#1b4374" />
    </g>
    <g fill="#70afff">
      <circle cx="138" cy="141" r="3.5" /><circle cx="322" cy="141" r="3.5" />
      <circle cx="230" cy="49" r="3.5" /><circle cx="230" cy="233" r="3.5" />
    </g>
    <path d="m230 80 49 20v34c0 31-20 51-49 65-29-14-49-34-49-65v-34z" fill="#4289ff" stroke="#7ab6ff" strokeWidth="2" />
    <path d="m230 81 48 20v33c0 30-20 50-48 64z" fill="#2260e3" />
    <path d="m230 94 37 15v25c0 23-15 40-37 52-22-12-37-29-37-52v-25z" fill="#113372" />
    <path d="m210 136 14 14 26-29" stroke="white" strokeLinecap="round" strokeLinejoin="round" strokeWidth="8" />
    {[FileCheck2, ScanSearch, Workflow, ChartNoAxesColumn].map((Icon, i) =>
      <g key={i} transform={'translate(' + (i % 2 ? 395 : 65) + ' ' + (i < 2 ? 66 : 215) + ')'}>
        <rect width="48" height="48" x="-24" y="-24" rx="10" stroke="#426b9f" fill="#132e54" />
        <Icon x="-11" y="-11" size={22} color="#8ec1ff" />
      </g>)}
  </svg>
}
