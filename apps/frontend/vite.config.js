import { readFileSync, writeFileSync, readdirSync } from 'node:fs'
import { resolve } from 'node:path'
import { createHash } from 'node:crypto'

function offlineShell() {
  let dir
  return {
    name: 'offline-shell',
    apply: 'build',
    configResolved(config) { dir = resolve(config.root, config.build.outDir) },
    closeBundle() {
      const files = ['/index.html', ...readdirSync(resolve(dir, 'assets'))
        .filter(name => /\.(js|css|woff2?|png|svg|webp|jpg)$/.test(name))
        .map(name => '/assets/' + name)]
      const worker = readFileSync('offline-worker.js','utf8')
      const version = createHash('sha256').update(worker).update(JSON.stringify(files))
        .update(readFileSync(resolve(dir, 'index.html'))).digest('hex')
      writeFileSync(resolve(dir,'sw.js'), 'const VERSION = "' + version + '", FILES = ' + JSON.stringify(files) + '\n' + worker)
    }
  }
}

import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [
    offlineShell(),
    react(),
    tailwindcss(),
  ],
  server: {
    host: "localhost",
    strictPort: true,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
});
