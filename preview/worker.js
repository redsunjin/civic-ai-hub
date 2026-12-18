// Cache only this project's five public resources. Never intercept other GitHub Pages.
const root = self.registration.scope
const prefix = "civic-preview:" + root + ":"
const version = prefix + "{{version}}"
const assets = ["index.html", "app.webmanifest", "icon-192.png", "icon-512.png"]
  .map(path => new URL(path, root).href)
self.addEventListener("install", event => {
  event.waitUntil(caches.open(version).then(cache =>
    cache.addAll(assets.map(url => new Request(url, {cache:"reload"})))))
})
self.addEventListener("activate", event => {
  event.waitUntil((async () => {
    const keys = await caches.keys()
    await Promise.all(keys.filter(key => key.startsWith(prefix) && key !== version)
      .map(key => caches.delete(key)))
    await self.clients.claim()
  })())
})
self.addEventListener("fetch", event => {
  const request = event.request
  if (request.method !== "GET") return
  const key = request.url === root ? assets[0] : request.url
  if (!assets.includes(key)) return
  event.respondWith((async () => {
    try {
      const response = await fetch(request, {cache:"no-cache"})
      if (response.status < 500) return response
    } catch { /* Only the bundled public snapshot is available offline. */ }
    const cached = await (await caches.open(version)).match(key)
    if (!cached) return Response.error()
    if (key !== assets[0]) return cached
    const body = (await cached.text()).replace('data-saved="no"', 'data-saved="yes"')
    return new Response(body, {headers:{"Content-Type":"text/html; charset=utf-8"}})
  })())
})
