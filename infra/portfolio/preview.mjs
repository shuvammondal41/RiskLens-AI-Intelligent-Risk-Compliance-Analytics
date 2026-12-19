import { createServer } from 'node:http'
import { extname } from 'node:path'
import { files, headers, types } from './bundle.mjs'

createServer((req, res) => {
  const path = new URL(req.url, 'http://127.0.0.1').pathname
  const file = files.has(path) ? path : '/index.html'
  if (!['GET', 'HEAD'].includes(req.method) || path.startsWith('/api/')) {
    res.writeHead(404).end()
    return
  }
  res.writeHead(200, { ...headers, 'Content-Type': types[extname(file)] })
  res.end(files.get(file))
}).listen(4186, '127.0.0.1', () => console.log('Portfolio preview at http://127.0.0.1:4186'))
