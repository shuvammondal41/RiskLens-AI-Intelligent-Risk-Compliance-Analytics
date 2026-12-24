# Vercel Hobby · Static portfolio only

**Prepared locally. No hosted deployment. Production remains on HOLD.** The target is ₹0 per month for a personal, non-commercial portfolio within [Hobby allowances](https://vercel.com/docs/plans/hobby) and [Vercel terms](https://vercel.com/legal/terms). Use the included domain. Avoid paid add-ons, functions, databases, analytics and external AI. Check current eligibility and quotas before publication. Disable the demo if it exceeds free limits.

## Dashboard configuration after publication approval

Import can create a deployment immediately. Wait for approval **before** connecting GitHub, pushing to any linked branch or importing the project. Preview deployments also publish content.

| Dashboard setting | Value |
|---|---|
| Account / plan | Personal / Hobby |
| Repository | `shuvammondal41/RiskLens-AI-Intelligent-Risk-Compliance-Analytics` |
| Project name | `risklens-ai-portfolio` if available |
| Production branch for the portfolio | `main` after the reviewed commit reaches GitHub |
| Root Directory | `./` (repository root) |
| Framework Preset | Other |
| Node.js Version | 24.x |
| Install Command | `npm ci` |
| Build Command | `npm run build:portfolio` |
| Output Directory | `frontend/portfolio-dist` |
| Environment Variables | None in any environment |
| Domain | Assigned `vercel.app` hostname |

[vercel.json](../../vercel.json) supplies the build settings, a [Vite SPA fallback](https://vercel.com/docs/frameworks/frontend/vite) to `/index.html` and security headers. Existing static assets must take precedence. The Vite portfolio build has its own HTML, no public directory, no dotenv files and no API proxy. Only the static output may be served. The root workspace lockfile, synthetic PDF and review script are outside the frontend directory. Keep the root setting even though the application code is in `frontend/`.

The repository pins 24.24.0 in CI and `.nvmrc`. The [Vercel Node runtime selection](https://vercel.com/docs/functions/runtimes/node-js/node-js-versions) also considers the package engine range. Check the actual Node and npm versions in build logs. Local checks used Node 26.0.0 and npm 12.2.2.

## Rehearse locally

```sh
npm ci
npm run lint
npm test
npm run build
npm run build:portfolio
node infra/portfolio/preview.mjs
```

Open http://127.0.0.1:4186 and stop the loopback server with Ctrl+C before running `npm run test:portfolio`. See [verification](DEPLOYMENT_CHECKLIST.md). The normal `npm run build` emits the authenticated client under `frontend/dist`. Never select that output for this static site. Do not define `VITE_*` variables, connect a backend or add an API rewrite.

## After a separately approved deployment

Check hard refreshes on all five [routes](../portfolio/PORTFOLIO_DEMO.md), MIME types for hashed assets and the PDF, the `connect-src 'none'` header, a clean console and no cookies, fetches or XHR. Compare the downloaded report digest to the committed PDF. These are pending hosted checks. If any fail, disable access or roll back to a previously reviewed static deployment. Do not promote the authenticated client as a fallback.
