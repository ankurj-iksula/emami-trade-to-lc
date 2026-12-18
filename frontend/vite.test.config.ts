// Purpose: runs the screens on test data, without a backend, for checks on a developer machine.
// The test data is in test/ and reaches the screens only through this file. The app and its build
// (vite.config.ts) never use it.
import { defineConfig, mergeConfig } from 'vite';
import { fileURLToPath, URL } from 'node:url';
import app from './vite.config';

const at = (p: string) => fileURLToPath(new URL(p, import.meta.url));

export default defineConfig(({ command }) => {
  if (command === 'build') throw new Error('The test data is never built. Use vite.config.ts.');
  // The test alias must win over the general '@' alias, so it is merged second.
  return mergeConfig(app, defineConfig({
    plugins: [{ name: 'test-entry', transformIndexHtml: { order: 'pre', handler: (html: string) => html.replace('/src/main.tsx', '/test/main.tsx') } }],
    resolve: { alias: [{ find: '@/api/adapter', replacement: at('./test/data/adapter.ts') }] },
  }));
});
