// Shared imports let pointer/keyboard intent warm only the requested page chunk.
export const publicPages = {
  '/': () => import('../views/LandingView.vue'),
  '/projects': () => import('../views/ProjectsView.vue'),
  '/docs': () => import('../views/DocsView.vue'),
  '/privacy': () => import('../views/PrivacyView.vue'),
  '/demo': () => import('../views/DemoView.vue'),
}
const warming = new Set()
export function prefetchPublicPage(path) {
  const connection = navigator.connection
  if (connection?.saveData || /(^|-)2g$/.test(connection?.effectiveType || '') || !publicPages[path] || warming.has(path)) return
  warming.add(path)
  publicPages[path]().catch(() => { warming.delete(path) })
}
