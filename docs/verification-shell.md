# Enterprise application shell verification

Recorded 2026-12-15 on macOS arm64. The working tree was based on `a539abfea800d216eac3f1a073e3dedd1bf2915e`. Local evidence in ignored `reports/generated/shell-verification/` includes `commands.json`, `browser.json` and `source.sha256`. The source manifest SHA-256 is `977a89b8ace275f700cf29f6c419cffaf4c25d9a0f1f3251649e80714b944072`. Checks were performed during implementation without independent sign-off.

## Executed checks

| Check | Observed result |
| --- | --- |
| Node 26.0.0, npm 12.2.2, clean temporary workspace | After populating the package cache, `npm ci --offline --cache .npm-cache --no-audit --no-fund` installed 329 packages. npm blocked the optional fsevents install script. |
| `npm run lint`, `npm test`, `npm run build` | ESLint passed, Vitest 5.1.2 passed 63 tests in eight files, TypeScript and Vite 8.4.2 production build passed in both workspaces. |
| Production output | The first comparison found extra Tailwind utilities in the temporary copy. After limiting discovery to application sources, SHA-256 matched for all 13 output files. Three known fixture markers were absent from the JavaScript bundles. |
| `PLAYWRIGHT_EXTERNAL_SERVER=1 PLAYWRIGHT_CHANNEL=chrome npm run test:e2e -- --workers=2` with Vite running | 11 passed in 24.4 seconds. Browser installation initially failed DNS and sandboxed Chrome aborted before assertions. The approved retry used installed Chrome. |
| `python -m pytest tests/security -q` | 179 passed. The targeted HTTP security run also passed 26 cases with seven PostgreSQL authentication tests skipped. Counts overlap the broader suite. |
| Pinned Python 3.12.13 environment, `python -m pytest -m 'not integration' -q --tb=short -rs` | 893 passed, two opt-in scale tests skipped, 33 integration tests deselected, four warnings. |
| `python -m mypy` and the Ruff scope in [CI](../.github/workflows/ci.yml) | Mypy 1.19.1 passed on 75 source files. Ruff 0.16.4 lint and formatting passed on 171 files. |

For the full Python checks, create a separate Python 3.12 environment and run `uv pip install --python "$VIRTUAL_ENV/bin/python" -r pyproject.toml --all-extras`. On this Mac, the final test process used `DYLD_FALLBACK_LIBRARY_PATH="$VIRTUAL_ENV/lib/python3.12/site-packages/sklearn/.dylibs"` so XGBoost could load the installed OpenMP library. No system libraries were modified.

The first backend attempts lacked FastAPI and mypy. After dependency installation, duplicate API and integration module names blocked collection. Packaging the API tests separately resolved that conflict. Failing assertions exposed a strict JSON integer validator on a string query parameter and CORS outside development. Query version validation now accepts positive integers from URLs and CORS middleware runs only in development. Static checks also required narrowing nullable evaluation metrics, removing a duplicate local annotation and separating NumPy arrays from list variables. The final run used all pinned extras after the partial environment lacked ML dependencies.

## Browser inspection

Chrome DevTools used an isolated browser context, [synthetic API responses](../tests/e2e/workspace-fixture.mjs) and grants derived from [the Python allowlist](../backend/app/modules/identity/permissions.py). The browser sweep opened every permitted administrator destination from visible navigation, checked the heading, waited for loading, checked page width and alerts, and ran axe-core 4.14.1 with WCAG 2.0 and 2.1 A/AA, 2.2 AA and best-practice tags.

| CSS viewport | Theme | Destinations | Horizontal page overflow | Automated violations |
| --- | --- | ---: | ---: | ---: |
| 1440 × 900 | Light | 16 | 0 | 0 |
| 1024 × 768 | Light | 16 | 0 | 0 |
| 768 × 1024 | Dark | 16 | 0 | 0 |
| 390 × 844 | Light | 16 | 0 | 0 |
| 320 × 740 | Light | 16 | 0 | 0 |

The administrator saw 16 links, analysts and auditors saw 14 each and the viewer saw four. Only the administrator could open audit logs. The viewer saw no raw risk preview or export action. Keyboard checks covered search, heatmap movement, Escape, profile focus return and drawers. Playwright exercised deep links, reload, logout, session rejection, pagination, filtering and CSV content. See the [screenshots and guide](application-shell.md).

**Verification limits.** These fixtures exercise the interface. They cannot establish real login, SQL data isolation, refresh rotation, export audit persistence or production metrics. Docker and PostgreSQL were unavailable. Run the [disposable database suite](development.md) and a live four-role smoke test before release. Automated accessibility checks do not establish WCAG conformance. Screen-reader testing, other browsers, hosted CI and the Node 24 container remain open.
