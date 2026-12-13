# Authentication and identity API

All paths use `/api/v1`. Public health/readiness remain public. Swagger/OpenAPI is development/test only and protected operations describe HTTP Bearer. Responses/errors never return credential hashes or stack traces. No endpoint accepts an actor or role header as authentication.

| Method/path | Contract |
| --- | --- |
| POST /auth/login | JSON email/password; exact configured Origin; bounded rate-limited generic failure. Returns access_token/token_type/expires_in and sets HttpOnly refresh plus readable, session-bound CSRF cookies. |
| POST /auth/refresh | JSON `{}`; exact Origin and X-CSRF-Token matching cookie/session hash. Consumes old token and sets rotated cookie. Replay revokes family. No refresh token in JSON. |
| POST /auth/logout | Same Origin/CSRF requirements; revoke family, expire both cookies, 204. Invalid/expired sessions may return 401/403; client clears memory but reports unconfirmed server revocation. |
| GET /auth/me | Bearer + live session; current id, role, department_id. |
| GET /users | Administrator only; limit 1–100, bounded offset; masked email and safe account metadata. |
| POST /users | Administrator only; email, password, display_name, role, department_id; strict field allowlist; creates active non-demo account and audited grant. Returns id. |
| PUT /users/{user_id} | Administrator only; complete role, department_id, is_active and optional replacement password. No direct password_hash/is_demo/id updates. Revokes all target sessions atomically. Refuses removal of last active real admin (demo accounts do not count). |

Non-admin accounts need an active department. Role codes are `admin`, `analyst`, `auditor`, `viewer`. Password policy is in SECURITY.md. Administrators can assign other administrators; protect this role operationally. There is no public registration or password-reset link. Query/UI role values are informational; server/domain checks remain authoritative.

Supported browser flow: sign in at `/sign-in`, use in-memory bearer for protected calls, refresh after page reload using the HttpOnly cookie plus readable CSRF cookie, explicitly sign out. The shared client coalesces refresh within a tab. Concurrent refresh across tabs intentionally triggers strict replay handling and can require signing in again. Cookie-based operations require a browser Origin; CLI API clients must explicitly send the configured origin, cookie jar and CSRF header. Never paste credentials/JWTs into public logs.

The production UI must share the API origin through a trusted TLS proxy. The development Vite proxy already presents `/api` under port 5173. Production API rejects plain HTTP outside health/readiness; configure only the actual TLS proxy IPs as Uvicorn's forwarded-header trust list. Do not use a wildcard trusted proxy list.
