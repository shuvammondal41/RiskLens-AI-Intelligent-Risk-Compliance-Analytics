// Check the exact output before deployment and again before local preview.
import { createHash } from 'node:crypto'
import { readFileSync, readdirSync } from 'node:fs'

import assert from 'node:assert/strict'
import config from '../../vercel.json' with { type: 'json' }

assert.equal(config.outputDirectory, 'frontend/portfolio-dist')
assert.deepEqual(config.rewrites, [{ source: '/(.*)', destination: '/index.html' }])
export const headers = Object.fromEntries(config.headers[0].headers.map((h) => [h.key, h.value]))
export const types = {
  '.js': 'text/javascript',
  '.css': 'text/css',
  '.html': 'text/html',
  '.pdf': 'application/pdf',
  '.woff2': 'font/woff2',
}
export const files = new Map()
for (const name of readdirSync(config.outputDirectory, { recursive: true })) {
  if (name === 'assets') continue
  assert.match(name, /^(index\.html|assets\/[\w.-]+\.(js|css|pdf|woff2))$/)
  const bytes = readFileSync(config.outputDirectory + '/' + name)
  if (name.endsWith('.pdf')) {
    assert.equal(
      createHash('sha256').update(bytes).digest('hex'),
      'e73cb458719dff8e71fcba093e4b72a1b73ae7692f5f5d14b9e172737e340dc4',
    )
    assert.deepEqual(bytes, readFileSync('reports/generated/sample_executive_audit.pdf'))
  } else if (!name.endsWith('.woff2')) {
    const privatePattern =
      /\/api\/|localhost|127\.0\.0\.1|\.internal\b|auth_signing_key|db_password|BEGIN .*PRIVATE KEY|Bearer |postgres(?:ql)?[:+]|access_token|refresh_token|VITE_|actor_id|dataset_id|bank_account|[\da-f]{8}-(?:[\da-f]{4}-){3}[\da-f]{12}/i
    if (privatePattern.test(bytes.toString())) throw new Error('Unexpected private marker in ' + name)
  }
  files.set('/' + name, bytes)
}

assert.ok(files.has('/index.html'))
assert.equal([...files.keys()].filter((f) => f.endsWith('.pdf')).length, 1)
assert.match(headers['Content-Security-Policy'], /connect-src 'none'/)
console.log('Static portfolio checks passed for', files.size, 'files')
