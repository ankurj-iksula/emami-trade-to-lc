// Purpose: the one place that names the API the screens talk to: the Django REST API under /api.
// The test setup (vite.test.config.ts) replaces this file with test data; the app never holds any.
export { liveApi as api } from './live';
